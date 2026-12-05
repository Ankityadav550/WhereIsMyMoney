from __future__ import annotations

import json
import re
import time
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from backend import config, database as db, intelligence as intel
from backend.tools import (
    ANALYSIS_TOOLS,
    TOOL_REGISTRY,
    groq_tool_schemas,
    reset_transaction_context,
    reset_user_context,
    set_transaction_context,
    set_user_context,
)

logger = config.get_logger("whereismymoney.agent")


class AgentState(TypedDict, total=False):
    user_id: int
    goal: str
    savings_goal: float
    auto_execute: bool
    transactions: list[dict[str, Any]]
    mode: str
    selected_tools: list[dict[str, Any]]
    tool_trace: list[dict[str, Any]]
    findings: dict[str, Any]
    report: dict[str, Any]
    plan: dict[str, Any]
    planned_actions: list[dict[str, Any]]
    approved_actions: list[dict[str, Any]]
    execution: list[dict[str, Any]]
    verification: dict[str, Any]
    explanation: str
    errors: list[dict[str, Any]]
    status: str


_CURRENCY_PREFIX_RE = re.compile(r"(?:₹|rs\.?|inr)\s*(\d[\d,]*(?:\.\d+)?)\b", re.IGNORECASE)
_CURRENCY_SUFFIX_RE = re.compile(r"\b(\d[\d,]*(?:\.\d+)?)\s*(?:₹|rs\.?|inr)\b", re.IGNORECASE)
_ACTION_NUM_RE = re.compile(
    r"\b(?:save|saving|savings|target|cut|reduce|budget|limit)\s+(?:of|by|to|around|about|approx\.?)?\s*(\d[\d,]*(?:\.\d+)?)\b(?!\s*(?:%|percent|months?|mos?|days?|weeks?|wks?|years?|yrs?|hours?|hrs?|transactions?|txns?|items?|times?)\b)",
    re.IGNORECASE,
)
_PLAIN_NUM_RE = re.compile(r"\b(\d[\d,]*(?:\.\d+)?)\b")
_UNIT_AFTER_RE = re.compile(
    r"^\s*(?:%|percent|months?|mos?|days?|weeks?|wks?|years?|yrs?|hours?|hrs?|transactions?|txns?|items?|times?)\b",
    re.IGNORECASE,
)
_PERIOD_BEFORE_RE = re.compile(r"\b(?:last|past|next|over|in|for|top)\s+$", re.IGNORECASE)
_GOAL_KEYWORDS = ("save", "saving", "savings", "target", "cut", "reduce", "budget", "limit", "₹", "rs", "inr")
_ACTION_KEYWORDS = ("save", "saving", "savings", "target", "cut", "reduce", "budget", "limit")


def _parse_pos_float(raw: str) -> float | None:
    try:
        val = float(raw.replace(",", ""))
        return val if val > 0 else None
    except ValueError:
        return None


def _extract_goal_amount(goal: str, default_amount: float) -> float:
    """Extract an intended currency or savings-target number while ignoring unrelated durations/counts."""
    text = goal or ""
    low = text.lower()

    currency_matches: list[tuple[int, float]] = []
    for pattern in (_CURRENCY_PREFIX_RE, _CURRENCY_SUFFIX_RE):
        for m in pattern.finditer(text):
            val = _parse_pos_float(m.group(1))
            if val is not None:
                currency_matches.append((m.start(), val))

    if currency_matches:
        currency_matches.sort(key=lambda item: item[0])
        for pos, val in currency_matches:
            context_before = low[max(0, pos - 40) : pos]
            if any(kw in context_before for kw in _ACTION_KEYWORDS):
                return val
        return currency_matches[0][1]

    if not any(w in low for w in _GOAL_KEYWORDS):
        return float(default_amount)

    act_m = _ACTION_NUM_RE.search(text)
    if act_m:
        val = _parse_pos_float(act_m.group(1))
        if val is not None:
            return val

    for m in _PLAIN_NUM_RE.finditer(text):
        after = text[m.end() :]
        before = text[max(0, m.start() - 16) : m.start()]
        if _UNIT_AFTER_RE.match(after) or _PERIOD_BEFORE_RE.search(before):
            continue
        val = _parse_pos_float(m.group(1))
        if val is not None:
            return val

    return float(default_amount)


def select_tools_for_goal(goal: str, savings_goal: float) -> list[dict[str, Any]]:
    """Select only the analytical tools relevant to the user's natural-language goal."""
    g = (goal or "").lower()
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(name: str, args: dict[str, Any] | None = None) -> None:
        if name not in seen and name in TOOL_REGISTRY:
            seen.add(name)
            selected.append({"name": name, "args": args or {}})

    # Intent matching
    asks_trend = any(w in g for w in ("increase", "spike", "why", "higher", "month", "compare", "trend", "change", "jumped"))
    asks_category = any(w in g for w in ("category", "categories", "where", "spending", "spend", "most", "breakdown"))
    asks_unusual = any(w in g for w in ("unusual", "anomaly", "anomalies", "outlier", "spike", "big", "large", "why"))
    asks_dup = any(w in g for w in ("duplicate", "double", "twice", "repeated charge", "error"))
    asks_rec = any(w in g for w in ("subscription", "recurring", "autopay", "netflix", "spotify", "bill", "bills", "emi"))
    asks_save = any(w in g for w in ("save", "saving", "savings", "budget", "cut", "reduce", "goal", "plan", "limit"))

    if asks_trend:
        _add("analyze_monthly_spending")
        _add("compare_months")
        _add("analyze_category_spending")
    if asks_category:
        _add("analyze_category_spending")
    if asks_unusual:
        _add("detect_unusual_transactions")
    if asks_dup:
        _add("detect_possible_duplicates")
    if asks_rec:
        _add("identify_recurring_payments")
    if asks_save:
        _add("analyze_category_spending")
        _add("identify_recurring_payments")
        _add("calculate_savings_opportunities", {"savings_goal": savings_goal})

    # Broad / default investigation if no narrow keywords matched
    if not selected or any(w in g for w in ("all", "everything", "full", "audit", "overview")) or (
        "investigate" in g and not (asks_dup or asks_rec or asks_unusual or asks_trend)
    ):
        _add("analyze_monthly_spending")
        _add("compare_months")
        _add("analyze_category_spending")
        _add("detect_unusual_transactions")
        _add("detect_possible_duplicates")
        _add("identify_recurring_payments")
        _add("calculate_savings_opportunities", {"savings_goal": savings_goal})

    return selected


def _plan_and_run_tools_with_groq(
    goal: str,
    savings_goal: float,
    tx_summary: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Run multi-turn tool-calling with Groq, returning (selected, trace, outputs_by_tool)."""
    from groq import Groq

    client = Groq(api_key=config.get_groq_api_key())
    model = config.get_groq_model()
    schemas = groq_tool_schemas(ANALYSIS_TOOLS)

    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "You are an autonomous personal-finance investigation agent. "
                "Inspect the user's goal and select ONLY the relevant analytical tools to answer it accurately. "
                "Do not call unnecessary tools. After inspecting tool outputs, stop calling tools and summarize what you found."
            ),
        },
        {
            "role": "user",
            "content": (
                f"User goal: {goal}\n"
                f"Monthly savings target: ₹{savings_goal:,.2f}\n"
                f"Dataset summary: {tx_summary}\n"
                "Select and invoke the tools needed to investigate this goal."
            ),
        },
    ]

    selected: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []
    outputs: dict[str, Any] = {}
    step_num = 1

    for _round in range(3):
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=schemas,
            tool_choice="auto",
            temperature=0.1,
            max_tokens=600,
        )
        msg = resp.choices[0].message
        tool_calls = getattr(msg, "tool_calls", None) or []
        if not tool_calls:
            break

        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments or "{}",
                        },
                    }
                    for tc in tool_calls
                ],
            }
        )

        for tc in tool_calls:
            tname = tc.function.name
            try:
                targs = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                targs = {}
            if tname == "calculate_savings_opportunities" and "savings_goal" not in targs:
                targs["savings_goal"] = savings_goal

            selected.append({"name": tname, "args": targs})
            t0 = time.perf_counter()
            if tname in TOOL_REGISTRY:
                try:
                    res = TOOL_REGISTRY[tname].invoke(targs)
                    status = "success"
                    outputs[tname] = res
                except Exception as exc:
                    res = {"error": str(exc)}
                    status = "error"
            else:
                res = {"error": f"Unknown tool: {tname}"}
                status = "error"
            dur_ms = round((time.perf_counter() - t0) * 1000, 1)

            trace.append(
                {
                    "step": step_num,
                    "tool": tname,
                    "input": targs,
                    "output_summary": _summarize_tool_output(tname, res),
                    "output": res,
                    "duration_ms": dur_ms,
                    "status": status,
                }
            )
            step_num += 1
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(res)[:6000],
                }
            )

    return selected, trace, outputs


def _summarize_tool_output(tool_name: str, res: Any) -> str:
    if isinstance(res, dict) and "error" in res:
        return f"Error: {res['error']}"
    if tool_name == "analyze_monthly_spending":
        ms = res.get("months", [])
        return f"Analyzed {len(ms)} month(s); avg expense ₹{res.get('average_monthly_expense', 0):,.2f}."
    if tool_name == "compare_months":
        if not res.get("comparable"):
            return res.get("reason", "Insufficient months to compare.")
        delta = res.get("expense_delta", 0.0)
        sign = "+" if delta >= 0 else ""
        return f"{res.get('previous_month')} -> {res.get('current_month')}: {sign}₹{delta:,.2f} ({res.get('expense_delta_pct', 0):+.1f}%)."
    if tool_name == "analyze_category_spending":
        cats = res.get("categories", [])
        top = cats[0]["category"] if cats else "None"
        return f"Analyzed {len(cats)} categories; top spend: {top}."
    if tool_name == "detect_unusual_transactions":
        return f"Flagged {res.get('count', 0)} statistically unusual transaction(s)."
    if tool_name == "detect_possible_duplicates":
        return f"Found {res.get('count', 0)} duplicate candidate group(s) for review."
    if tool_name == "identify_recurring_payments":
        return f"Detected {res.get('count', 0)} recurring payment pattern(s)."
    if tool_name == "calculate_savings_opportunities":
        sugs = res.get("savings_suggestions", [])
        return f"Generated {len(sugs)} savings recommendation(s) toward ₹{res.get('savings_goal', 0):,.2f}."
    if tool_name in {"create_budget", "create_reminder"}:
        return f"Saved {res.get('type')} #{res.get('id')}."
    if tool_name == "verify_saved_action":
        return f"Verified {res.get('action_type')} #{res.get('record_id')}: {res.get('verified')}."
    return "Completed."


def _run_selected_tools_node(state: AgentState) -> dict[str, Any]:
    goal = state["goal"]
    savings_goal = _extract_goal_amount(goal, float(state.get("savings_goal", 2000.0)))
    rows = state.get("transactions") or []
    errors = list(state.get("errors") or [])

    if not rows:
        raise ValueError("Upload transactions before investigating.")

    tx_summary = (
        f"{len(rows)} transactions spanning "
        f"{min(str(r.get('date', '')) for r in rows)} to {max(str(r.get('date', '')) for r in rows)}."
    )

    mode = "deterministic"
    selected: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []
    outputs: dict[str, Any] = {}

    if config.has_groq_api_key():
        try:
            selected, trace, outputs = _plan_and_run_tools_with_groq(goal, savings_goal, tx_summary)
            if selected:
                mode = "groq_tool_calling"
            else:
                errors.append(
                    {
                        "stage": "tool_selection",
                        "error": f"Groq model '{config.get_groq_model()}' returned no tool calls.",
                        "recovery": "Automatically fell back to deterministic goal-aware tool selector.",
                    }
                )
        except Exception as exc:
            logger.warning("Groq tool-calling failed, falling back to deterministic planner: %s", exc)
            errors.append(
                {
                    "stage": "tool_selection",
                    "error": str(exc),
                    "recovery": "Automatically fell back to deterministic goal-aware tool selector.",
                }
            )
            selected, trace, outputs = [], [], {}

    if not selected:
        selected = select_tools_for_goal(goal, savings_goal)
        for idx, spec in enumerate(selected, start=1):
            tname = spec["name"]
            targs = spec.get("args") or {}
            t0 = time.perf_counter()
            try:
                res = TOOL_REGISTRY[tname].invoke(targs)
                status = "success"
                outputs[tname] = res
            except Exception as exc:
                res = {"error": str(exc)}
                status = "error"
                errors.append({"stage": f"tool:{tname}", "error": str(exc), "recovery": "Skipped failing tool."})
            dur_ms = round((time.perf_counter() - t0) * 1000, 1)
            trace.append(
                {
                    "step": idx,
                    "tool": tname,
                    "input": targs,
                    "output_summary": _summarize_tool_output(tname, res),
                    "output": res,
                    "duration_ms": dur_ms,
                    "status": status,
                }
            )

    # Full report metrics for dashboard cards & legacy compatibility, grounded in actual user transactions
    uid = int(state["user_id"])
    budgets = db.get_table("budgets", uid)
    settings = db.get_settings(uid)
    full_report = intel.investigate(
        rows,
        savings_goal=savings_goal,
        budgets=budgets,
        essential_categories=settings.get("essential_categories"),
    )

    # Synthesize key findings from the tools that actually ran
    key_findings: list[str] = []
    if "compare_months" in outputs:
        cm = outputs["compare_months"]
        if cm.get("comparable"):
            delta = cm["expense_delta"]
            direction_word = "increased" if delta > 0 else "decreased"
            top_inc = cm.get("top_increases", [])
            top_driver = f" Top driver: {top_inc[0]['category']} ({top_inc[0]['delta']:+,.0f})." if top_inc else ""
            key_findings.append(
                f"Monthly spending {direction_word} by ₹{abs(delta):,.2f} ({cm['expense_delta_pct']:+.1f}%) "
                f"from {cm['previous_month']} (₹{cm['previous_expense']:,.2f}) to {cm['current_month']} (₹{cm['current_expense']:,.2f}).{top_driver}"
            )
        else:
            key_findings.append(cm.get("reason", "Single-month dataset."))

    if "analyze_category_spending" in outputs:
        cats = outputs["analyze_category_spending"].get("categories", [])
        if cats:
            c0 = cats[0]
            key_findings.append(
                f"Top spending category is {c0['category']} ({c0['category_type']}) at ₹{c0['amount']:,.2f} ({c0['share_pct']:.1f}% of expenses)."
            )

    if "detect_unusual_transactions" in outputs:
        u = outputs["detect_unusual_transactions"]
        if u.get("count", 0) > 0:
            top_u = u["unusual_transactions"][0]
            key_findings.append(
                f"Flagged {u['count']} unusual transaction(s); largest is {top_u['merchant']} for ₹{top_u['amount']:,.2f} on {top_u['date']}."
            )
        else:
            key_findings.append("No statistically unusual spending spikes were detected.")

    if "detect_possible_duplicates" in outputs:
        d = outputs["detect_possible_duplicates"]
        if d.get("count", 0) > 0:
            key_findings.append(
                f"Detected {d['count']} possible duplicate group(s) requiring manual review (not classified as fraud)."
            )
        else:
            key_findings.append("No candidate duplicate charges were detected.")

    if "identify_recurring_payments" in outputs:
        rec = outputs["identify_recurring_payments"].get("recurring_candidates", [])
        subs = [r for r in rec if r["classification"] == "Likely Subscription"]
        bills = [r for r in rec if r["classification"] == "Recurring Bill"]
        key_findings.append(
            f"Identified {len(rec)} recurring pattern(s): {len(subs)} likely subscription(s), {len(bills)} recurring bill(s)."
        )

    if "calculate_savings_opportunities" in outputs:
        sav = outputs["calculate_savings_opportunities"]
        sugs = sav.get("savings_suggestions", [])
        planned_cut = sum(s["monthly_reduction_target"] for s in sugs)
        key_findings.append(
            f"Identified ₹{planned_cut:,.2f}/month in potential discretionary/trend reductions across {len(sugs)} category target(s)."
        )

    return {
        "savings_goal": savings_goal,
        "mode": mode,
        "selected_tools": [s["name"] for s in selected],
        "tool_trace": trace,
        "findings": {
            "summary_points": key_findings,
            "tool_outputs": outputs,
        },
        "report": full_report,
        "errors": errors,
    }


def _build_plan_node(state: AgentState) -> dict[str, Any]:
    report = state["report"]
    outputs = state["findings"].get("tool_outputs", {})
    planned: list[dict[str, Any]] = []
    idx = 0

    # Propose budgets from savings suggestions when savings/categories were analyzed
    sugs = outputs.get("calculate_savings_opportunities", {}).get(
        "savings_suggestions", report.get("savings_suggestions", [])
    )
    if "calculate_savings_opportunities" in outputs or "analyze_category_spending" in outputs:
        for s in sugs[:3]:
            limit = s.get("suggested_monthly_budget") or max(1.0, round(s.get("current_monthly_avg", 0) - s["monthly_reduction_target"], 2))
            if limit <= 0:
                limit = max(1.0, float(s["monthly_reduction_target"]))
            planned.append(
                {
                    "action_index": idx,
                    "type": "budget",
                    "category": s["category"],
                    "amount": round(float(limit), 2),
                    "reduction_target": round(float(s["monthly_reduction_target"]), 2),
                    "description": f"Set monthly budget of ₹{limit:,.2f} for {s['category']} (save ~₹{s['monthly_reduction_target']:,.2f}/mo).",
                    "requires_confirmation": True,
                }
            )
            idx += 1

    # Propose reminders for recurring subscriptions or duplicate reviews
    rec_items = outputs.get("identify_recurring_payments", {}).get(
        "recurring_candidates", report.get("recurring_candidates", [])
    )
    if rec_items and ("identify_recurring_payments" in outputs or not planned):
        subs = [r["merchant"] for r in rec_items if r.get("classification") == "Likely Subscription"][:3]
        note = (
            f"Review recurring subscriptions: {', '.join(subs)}."
            if subs
            else "Review recurring payment candidates and verify which are still needed."
        )
        planned.append(
            {
                "action_index": idx,
                "type": "reminder",
                "title": "Review recurring payments & subscriptions",
                "due_date": "In 7 days",
                "note": note,
                "description": note,
                "requires_confirmation": True,
            }
        )
        idx += 1

    dup_items = outputs.get("detect_possible_duplicates", {}).get(
        "duplicate_candidates", report.get("duplicate_candidates", [])
    )
    if dup_items and "detect_possible_duplicates" in outputs:
        top_dup = dup_items[0]
        note = f"Verify {top_dup['occurrences']}x ₹{top_dup['amount']:,.2f} at {top_dup['merchant']} on {top_dup['date']} ({top_dup['match_basis']})."
        planned.append(
            {
                "action_index": idx,
                "type": "reminder",
                "title": "Verify possible duplicate transaction",
                "due_date": "In 3 days",
                "note": note,
                "description": note,
                "requires_confirmation": True,
            }
        )
        idx += 1

    # Always ensure at least one sensible review action if none proposed
    if not planned:
        planned.append(
            {
                "action_index": 0,
                "type": "reminder",
                "title": "Review spending investigation findings",
                "due_date": "In 7 days",
                "note": f"Follow up on goal: {state['goal']}",
                "description": f"Create review reminder for goal: {state['goal']}",
                "requires_confirmation": True,
            }
        )

    return {
        "plan": {"goal": state["goal"], "actions": planned},
        "planned_actions": planned,
    }


def _execute_actions_list(actions_to_run: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    executed: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    verified_records: list[dict[str, Any]] = []

    for act in actions_to_run:
        try:
            if act["type"] == "budget":
                res = TOOL_REGISTRY["create_budget"].invoke(
                    {"category": act["category"], "monthly_limit": float(act["amount"])}
                )
            else:
                res = TOOL_REGISTRY["create_reminder"].invoke(
                    {
                        "title": act.get("title", "Financial review reminder"),
                        "due_date": act.get("due_date", "In 7 days"),
                        "note": act.get("note", act.get("description", "")),
                    }
                )
            executed.append(res)
            ver = TOOL_REGISTRY["verify_saved_action"].invoke(
                {"action_type": res["type"], "record_id": res["id"]}
            )
            verified_records.append(ver)
        except Exception as exc:
            errors.append(
                {
                    "stage": f"execute:{act.get('type')}",
                    "error": str(exc),
                    "recovery": "Skipped failed action and continued remaining approved actions.",
                }
            )

    success = bool(executed) and all(v.get("verified") for v in verified_records)
    verification = {
        "success": success,
        "checked_actions": len(verified_records),
        "verified_count": sum(1 for v in verified_records if v.get("verified")),
        "details": verified_records,
    }
    return executed, verification, errors


def _execute_and_verify_node(state: AgentState) -> dict[str, Any]:
    planned = state.get("planned_actions", [])
    executed, verification, exec_errors = _execute_actions_list(planned)
    errors = list(state.get("errors") or []) + exec_errors
    return {
        "approved_actions": planned,
        "execution": executed,
        "verification": verification,
        "errors": errors,
        "status": "completed",
    }


def _synthesize_explanation_node(state: AgentState) -> dict[str, Any]:
    report = state["report"]
    findings_pts = state.get("findings", {}).get("summary_points", [])
    planned = state.get("planned_actions", [])
    executed = state.get("execution", [])
    status = state.get("status") or ("completed" if state.get("auto_execute", True) else "awaiting_approval")

    fallback_lines = [
        f"Reviewed {report['transaction_count']} transactions (Income: ₹{report['total_income']:,.2f}, Expenses: ₹{report['total_expense']:,.2f}, Net: ₹{report['net_cash_flow']:,.2f}).",
    ]
    fallback_lines.extend(f"- {pt}" for pt in findings_pts)
    if status == "awaiting_approval":
        fallback_lines.append(
            f"Prepared {len(planned)} proposed action(s) awaiting your confirmation before saving."
        )
    else:
        fallback_lines.append(
            f"Executed and verified {len(executed)} action(s) in SQLite."
        )
    msg = "\n".join(fallback_lines)

    errors = list(state.get("errors") or [])
    if config.has_groq_api_key():
        try:
            from groq import Groq

            c = Groq(api_key=config.get_groq_api_key())
            res = c.chat.completions.create(
                model=config.get_groq_model(),
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a concise, transparent financial analyst assistant. "
                            "Explain ONLY the supplied verified analysis and tool findings in INR (₹). "
                            "Clearly distinguish calculated facts from recommendations, and never label duplicates as fraud."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Goal: {state['goal']}\n"
                            f"Tools selected: {state.get('selected_tools')}\n"
                            f"Findings: {findings_pts}\n"
                            f"Status: {status}\n"
                            f"Planned actions: {planned}\n"
                            f"Executed: {executed}"
                        ),
                    },
                ],
                temperature=0.2,
                max_tokens=450,
            )
            content = (res.choices[0].message.content or "").strip()
            if content:
                msg = content
            else:
                errors.append(
                    {
                        "stage": "explanation_synthesis",
                        "error": f"Groq model '{config.get_groq_model()}' returned an empty explanation.",
                        "recovery": "Used deterministic verified summary.",
                    }
                )
        except Exception as exc:
            logger.warning("Groq explanation synthesis failed, using deterministic summary: %s", exc)
            errors.append(
                {
                    "stage": "explanation_synthesis",
                    "error": str(exc),
                    "recovery": "Used deterministic verified summary.",
                }
            )

    return {"explanation": msg, "status": status, "errors": errors}


def _route_after_plan(state: AgentState) -> str:
    return "execute_and_verify" if state.get("auto_execute", True) else "synthesize_explanation"


def _build_graph() -> Any:
    g = StateGraph(AgentState)
    g.add_node("run_tools", _run_selected_tools_node)
    g.add_node("build_plan", _build_plan_node)
    g.add_node("execute_and_verify", _execute_and_verify_node)
    g.add_node("synthesize_explanation", _synthesize_explanation_node)

    g.set_entry_point("run_tools")
    g.add_edge("run_tools", "build_plan")
    g.add_conditional_edges(
        "build_plan",
        _route_after_plan,
        {
            "execute_and_verify": "execute_and_verify",
            "synthesize_explanation": "synthesize_explanation",
        },
    )
    g.add_edge("execute_and_verify", "synthesize_explanation")
    g.add_edge("synthesize_explanation", END)
    return g.compile()


_COMPILED_GRAPH = _build_graph()


def run_agent(
    goal: str,
    savings_goal: float,
    transactions: list[dict[str, Any]],
    *,
    user_id: int,
    auto_execute: bool = True,
) -> dict[str, Any]:
    """Execute the LangGraph tool-calling financial investigation workflow."""
    tx_token = set_transaction_context(transactions)
    user_token = set_user_context(user_id)
    try:
        out = _COMPILED_GRAPH.invoke(
            {
                "user_id": user_id,
                "goal": goal,
                "savings_goal": savings_goal,
                "auto_execute": auto_execute,
                "transactions": transactions,
                "errors": [],
            }
        )
    finally:
        reset_user_context(user_token)
        reset_transaction_context(tx_token)

    status = out.get("status", "completed" if auto_execute else "awaiting_approval")
    verification = out.get("verification") or (
        {"success": False, "checked_actions": 0, "pending_approval": True}
        if not auto_execute
        else {"success": False, "checked_actions": 0}
    )

    run_id = db.create_agent_run(
        user_id=user_id,
        goal=goal,
        monthly_savings_goal=out.get("savings_goal", savings_goal),
        mode=out.get("mode", "deterministic"),
        status=status,
        selected_tools=out.get("selected_tools", []),
        tool_trace=out.get("tool_trace", []),
        findings=out.get("findings", {}),
        planned_actions=out.get("planned_actions", []),
        approved_actions=out.get("approved_actions", []),
        executed_actions=out.get("execution", []),
        verification=verification,
        explanation=out.get("explanation", ""),
        errors=out.get("errors", []),
    )

    return {
        "run_id": run_id,
        "goal": goal,
        "mode": out.get("mode", "deterministic"),
        "status": status,
        "selected_tools": out.get("selected_tools", []),
        "tool_trace": out.get("tool_trace", []),
        "findings": out.get("findings", {}),
        "report": out["report"],
        "plan": out["plan"],
        "planned_actions": out.get("planned_actions", []),
        "approved_actions": out.get("approved_actions", []),
        "execution": out.get("execution", []),
        "verification": verification,
        "explanation": out.get("explanation", ""),
        "errors": out.get("errors", []),
    }


def approve_agent_run(
    run_id: int,
    *,
    user_id: int,
    decisions: list[dict[str, Any]] | None = None,
    approve_all: bool = False,
) -> dict[str, Any]:
    """Execute user-approved planned actions for a paused investigation run and verify in SQLite."""
    run = db.get_agent_run(run_id, user_id)
    if not run:
        raise ValueError(f"Agent run #{run_id} was not found.")
    if run["status"] == "completed":
        return run

    planned = run.get("planned_actions", [])
    decision_map = {int(d["action_index"]): d for d in (decisions or [])}

    approved: list[dict[str, Any]] = []
    for act in planned:
        idx = int(act["action_index"])
        if approve_all:
            approved.append(dict(act))
        elif idx in decision_map and decision_map[idx].get("approved", False):
            item = dict(act)
            override_amt = decision_map[idx].get("override_amount")
            if override_amt is not None and item["type"] == "budget":
                item["amount"] = round(float(override_amt), 2)
                item["description"] = f"Set monthly budget of ₹{item['amount']:,.2f} for {item['category']}."
            approved.append(item)

    if not approved:
        verification = {
            "success": True,
            "checked_actions": 0,
            "verified_count": 0,
            "status": "declined_by_user",
        }
        db.update_agent_run(
            run_id,
            user_id,
            status="declined",
            approved_actions=[],
            executed_actions=[],
            verification=verification,
        )
        return db.get_agent_run(run_id, user_id) or {}

    user_token = set_user_context(user_id)
    try:
        executed, verification, exec_errors = _execute_actions_list(approved)
    finally:
        reset_user_context(user_token)

    errors = list(run.get("errors") or []) + exec_errors
    status = "completed" if verification.get("success") else "failed"

    db.update_agent_run(
        run_id,
        user_id,
        status=status,
        approved_actions=approved,
        executed_actions=executed,
        verification=verification,
        errors=errors,
    )
    return db.get_agent_run(run_id, user_id) or {}

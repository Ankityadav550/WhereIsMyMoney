from __future__ import annotations

from typing import Any
from pydantic import BaseModel, ConfigDict, Field, field_validator


class InvestigationRequest(BaseModel):
    goal: str = "Investigate my spending and suggest ways to save."
    monthly_savings_goal: float = Field(default=2000, ge=0)
    auto_execute: bool = True


class PlannedActionDecision(BaseModel):
    action_index: int
    approved: bool = True
    override_amount: float | None = Field(default=None, gt=0)


class ApproveRunRequest(BaseModel):
    decisions: list[PlannedActionDecision] = Field(default_factory=list)
    approve_all: bool = False


class BudgetCreate(BaseModel):
    category: str
    monthly_limit: float = Field(gt=0)


class ReminderCreate(BaseModel):
    title: str
    due_date: str
    note: str = ""


class ReminderStatusUpdate(BaseModel):
    status: str = Field(pattern="^(pending|completed|dismissed)$")


class SavingsGoalCreate(BaseModel):
    name: str = Field(min_length=1)
    target_amount: float = Field(gt=0)
    current_saved: float = Field(default=0.0, ge=0)
    monthly_target: float = Field(default=0.0, ge=0)
    target_date: str = ""


class SavingsGoalUpdate(BaseModel):
    current_saved: float | None = Field(default=None, ge=0)
    monthly_target: float | None = Field(default=None, ge=0)
    target_amount: float | None = Field(default=None, gt=0)
    status: str | None = Field(default=None, pattern="^(active|completed|paused)$")


class TransactionCategoryUpdate(BaseModel):
    category: str = Field(min_length=1)


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default_savings_goal: float | None = Field(default=None, ge=0)
    import_mode: str | None = Field(default=None, pattern="^(replace|append)$")
    essential_categories: list[str] | None = None
    currency_symbol: str | None = Field(default=None, min_length=1, max_length=5)
    extra: dict[str, Any] | None = None

    @field_validator("essential_categories")
    @classmethod
    def _validate_essentials(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        if len(v) > 50:
            raise ValueError("Too many essential categories (max 50).")
        return [str(item).strip() for item in v if str(item).strip()]

    @field_validator("extra")
    @classmethod
    def _validate_extra(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is None:
            return None
        allowed_extra = {"currency_symbol"}
        invalid = set(v.keys()) - allowed_extra
        if invalid:
            raise ValueError(f"Unsupported settings key(s): {', '.join(sorted(invalid))}")
        if "currency_symbol" in v:
            sym = str(v["currency_symbol"]).strip()
            if not (1 <= len(sym) <= 5):
                raise ValueError("currency_symbol must be 1 to 5 characters.")
            return {"currency_symbol": sym}
        return v


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)

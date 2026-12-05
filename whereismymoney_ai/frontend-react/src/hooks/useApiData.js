import { useCallback, useEffect, useRef, useState } from 'react';
import { extractApiError } from '../utils/format';

export function useApiData(fetcher, deps = []) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const reqIdRef = useRef(0);

  const load = useCallback(async () => {
    const reqId = ++reqIdRef.current;
    setLoading(true);
    setError(null);
    try {
      const res = await fetcher();
      if (reqId === reqIdRef.current) {
        setData(res);
      }
    } catch (err) {
      if (reqId === reqIdRef.current) {
        setError(extractApiError(err).message);
      }
    } finally {
      if (reqId === reqIdRef.current) {
        setLoading(false);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    load();
    return () => {
      reqIdRef.current += 1;
    };
  }, [load]);

  return { data, setData, loading, error, refresh: load };
}

import { useCallback, useEffect, useRef, useState } from "react";
import { apiErrorMessage } from "../services/api";

/** Load data with explicit loading and error states. `reload` keeps the old data on screen while it refreshes. */
export function useAsync<T>(load: () => Promise<T>, deps: React.DependencyList = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const latest = useRef(0);
  const reload = useCallback(async () => {
    const run = ++latest.current;
    try {
      const result = await load();
      if (run === latest.current) { setData(result); setError(null); }
    } catch (err) {
      if (run === latest.current) setError(apiErrorMessage(err));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => { setData(null); setError(null); reload(); return () => { latest.current++; }; }, [reload]);
  return { data, error, reload };
}

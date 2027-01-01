import { useCallback, useEffect, useRef, useState } from "react";
import { apiErrorMessage } from "../services/api";

/**
 * Load data with explicit loading and error states. `reload` keeps the old data on screen while it refreshes.
 * With `keep`, so does a change of `deps`; `loading` then says that newer data is on its way.
 */
export function useAsync<T>(load: () => Promise<T>, deps: React.DependencyList = [], keep = false) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const latest = useRef(0);
  const reload = useCallback(async () => {
    const run = ++latest.current;
    setLoading(true);
    try {
      const result = await load();
      if (run === latest.current) { setData(result); setError(null); }
    } catch (err) {
      if (run === latest.current) setError(apiErrorMessage(err));
    }
    if (run === latest.current) setLoading(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => { if (!keep) { setData(null); setError(null); } reload(); return () => { latest.current++; }; }, [reload, keep]);
  return { data, error, loading, reload };
}

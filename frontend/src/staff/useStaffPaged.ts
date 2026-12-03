import { useCallback, useEffect, useRef, useState } from "react";

type Params = Record<string, string | number | null | undefined>;

export function useStaffPaged<T>(url: string, params: Params) {
  const [rows, setRows] = useState<T[]>([]);
  const [count, setCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const seq = useRef(0);

  // строка, а не объект, чтобы зависимость useCallback сравнивалась по значению
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== null && v !== undefined && String(v).trim() !== "") sp.set(k, String(v).trim());
  }
  const qs = sp.toString();

  const reload = useCallback(async () => {
    const id = ++seq.current;
    setLoading(true);
    setError(false);
    try {
      const res = await fetch(qs ? `${url}?${qs}` : url, { credentials: "include" });
      if (!res.ok) throw new Error(String(res.status));
      const data = await res.json();
      if (id !== seq.current) return;
      setRows(data.results ?? []);
      setCount(data.count ?? 0);
    } catch {
      if (id === seq.current) setError(true);
    } finally {
      if (id === seq.current) setLoading(false);
    }
  }, [url, qs]);

  useEffect(() => { void reload(); }, [reload]);

  return { rows, count, loading, error, reload };
}
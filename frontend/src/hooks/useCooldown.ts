
import { useCallback, useEffect, useState } from "react";

export function useCooldown(seconds: number) {
  const [until, setUntil] = useState(0);
  const [now, setNow] = useState(() => Date.now());
  const remaining = Math.max(0, Math.ceil((until - now) / 1000));

  useEffect(() => {
    if (until <= Date.now()) return;
    const tick = () => {
      const n = Date.now();
      setNow(n);
      if (n >= until) window.clearInterval(id);
    };
    const id = window.setInterval(tick, 1000);
    document.addEventListener("visibilitychange", tick); // вернулись в приложение
    return () => {
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [until]);

  const start = useCallback(() => {
    const n = Date.now();
    setNow(n);
    setUntil(n + seconds * 1000);
  }, [seconds]);

  return { remaining, start };
}
import { useEffect, useRef } from "react";

const KEY = "lastActivity";

export function useIdleLogout(enabled: boolean, limitMs: number, onIdle: () => void) {
  const onIdleRef = useRef(onIdle);
  onIdleRef.current = onIdle; // чтобы интервал не пересоздавался при каждом рендере

  useEffect(() => {
    if (!enabled) return;

    const touch = () => localStorage.setItem(KEY, String(Date.now()));
    const events = ["mousemove", "keydown", "click", "scroll", "touchstart"];
    events.forEach((e) => window.addEventListener(e, touch, { passive: true }));
    touch();

    const id = setInterval(() => {
      const last = Number(localStorage.getItem(KEY) ?? Date.now());
      if (Date.now() - last > limitMs) {
        clearInterval(id);
        onIdleRef.current();
      }
    }, 30_000);

    return () => {
      events.forEach((e) => window.removeEventListener(e, touch));
      clearInterval(id);
    };
  }, [enabled, limitMs]);
}
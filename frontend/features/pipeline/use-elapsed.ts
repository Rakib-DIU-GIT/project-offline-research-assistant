"use client";

import { useEffect, useState } from "react";

/** Live elapsed milliseconds since `startedAt` while `running`. Client and backend share one machine clock. */
export function useElapsed(startedAt: string | null, running: boolean): number | null {
  const [now, setNow] = useState<number | null>(null);
  useEffect(() => {
    if (!running || !startedAt) return;
    const tick = () => setNow(Date.now());
    tick();
    const t = setInterval(tick, 200);
    return () => clearInterval(t);
  }, [running, startedAt]);
  if (!running || !startedAt || now == null) return null;
  return Math.max(0, now - new Date(startedAt).getTime());
}

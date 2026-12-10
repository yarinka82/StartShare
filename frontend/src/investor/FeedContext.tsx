import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "../api/client";

type Summary = { total: number; new: number; digest_enabled: boolean };
type Ctx = {
  summary: Summary;
  digestEnabled: boolean;
  refreshSummary: () => Promise<void>;
};


const FeedCtx = createContext<Ctx | null>(null);

/** Only the counters for the menu badge; the feed itself is loaded by FeedPage. */
export function FeedProvider({ children }: { children: ReactNode }) {
  const [summary, setSummary] = useState<Summary>({ total: 0, new: 0, digest_enabled: false });

  const refreshSummary = useCallback(async () => {
    try {
      setSummary(await api.getFeedSummary());
    } catch {
      /* the badge is not critical */
    }
  }, []);

  useEffect(() => { void refreshSummary(); }, [refreshSummary]);

  const value = useMemo(
  () => ({ summary, digestEnabled: summary.digest_enabled, refreshSummary }),
  [summary, refreshSummary],
);
  return <FeedCtx.Provider value={value}>{children}</FeedCtx.Provider>;
}

export function useFeedSummary(): Ctx {
  const ctx = useContext(FeedCtx);
  if (!ctx) throw new Error("useFeedSummary must be used inside FeedProvider");
  return ctx;
}
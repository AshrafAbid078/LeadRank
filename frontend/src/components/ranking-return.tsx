"use client";

import { createContext, useContext, useMemo, useRef } from "react";

type RankingReturn = { query: string; leadId: string; cursor?: string };
const Context = createContext<{
  take: (key: string) => RankingReturn | null;
  remember: (key: string, value: RankingReturn) => void;
} | null>(null);

export function RankingReturnProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const target = useRef<{ key: string; value: RankingReturn } | null>(null);
  const actions = useMemo(
    () => ({
      take(key: string) {
        const saved = target.current;
        target.current = null;
        return saved?.key === key ? saved.value : null;
      },
      remember(key: string, value: RankingReturn) {
        target.current = { key, value };
      },
    }),
    [],
  );
  return <Context.Provider value={actions}>{children}</Context.Provider>;
}

export function useRankingReturn() {
  return useContext(Context);
}

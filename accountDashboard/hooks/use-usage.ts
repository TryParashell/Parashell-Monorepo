"use client";

import * as React from "react";
import { useAccessToken, useAuth } from "@workos-inc/authkit-nextjs/components";
import type { UserUsage } from "@/lib/usage-data";

type UsageState = {
  data: UserUsage | null;
  loading: boolean;
  error: string | null;
};

export function useUsage(from: string, to: string): UsageState {
  const { user, loading: authLoading } = useAuth();
  const { getAccessToken } = useAccessToken();
  const [state, setState] = React.useState<UsageState>({
    data: null,
    loading: true,
    error: null,
  });

  const userId = user?.id;

  React.useEffect(() => {
    if (authLoading) {
      queueMicrotask(() => {
        setState((prev) => ({ ...prev, loading: true, error: null }));
      });
      return;
    }

    if (!userId) {
      queueMicrotask(() => {
        setState({ data: null, loading: false, error: "Not authenticated" });
      });
      return;
    }

    const controller = new AbortController();
    let active = true;

    async function load() {
      setState((prev) => ({ ...prev, loading: true, error: null }));
      try {
        const token = await getAccessToken();
        if (!token) {
          throw new Error("Not authenticated");
        }

        const response = await fetch("/api/usage", {
          method: "QUERY",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ from, to }),
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error(`Usage request failed (${response.status})`);
        }

        const usage = (await response.json()) as UserUsage;
        if (active) {
          setState({ data: usage, loading: false, error: null });
        }
      } catch (err) {
        if (controller.signal.aborted || !active) {
          return;
        }
        setState({
          data: null,
          loading: false,
          error: err instanceof Error ? err.message : "Failed to load usage",
        });
      }
    }

    load();

    return () => {
      active = false;
      controller.abort();
    };
  }, [from, to, userId, authLoading, getAccessToken]);

  return state;
}

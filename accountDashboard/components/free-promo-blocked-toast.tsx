"use client";

import { useEffect, useRef } from "react";
import { toast } from "sonner";

export function FreePromoBlockedToast({
  blocked,
  subscriptionId,
}: {
  blocked: boolean;
  subscriptionId: string | null;
}) {
  const shown = useRef(false);

  useEffect(() => {
    if (!blocked || !subscriptionId || shown.current) {
      return;
    }

    const storageKey = `free-promo-blocked:${subscriptionId}`;
    if (window.sessionStorage.getItem(storageKey)) {
      return;
    }

    shown.current = true;
    window.sessionStorage.setItem(storageKey, "1");
    toast.error("Sorry, you are only eligible for paid plans.");
  }, [blocked, subscriptionId]);

  return null;
}

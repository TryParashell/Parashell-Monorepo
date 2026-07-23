import { createEffect, onMount } from "solid-js";
import { useLocation } from "@solidjs/router";
import { initPosthog, capturePageview } from "~/lib/posthog";

export function Analytics() {
  const location = useLocation();

  onMount(() => {
    initPosthog();
  });

  createEffect(() => {
    const path = location.pathname;
    const search = location.search;
    const hash = location.hash;
    capturePageview(`${window.location.origin}${path}${search}${hash}`);
  });

  return null;
}

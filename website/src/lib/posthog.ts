import posthog, { type PostHog } from "posthog-js";

const KEY = import.meta.env.VITE_POSTHOG_KEY;
const HOST = import.meta.env.VITE_POSTHOG_HOST ?? "https://us.i.posthog.com";

let client: PostHog | null = null;

export function initPosthog(): PostHog | null {
  if (typeof window === "undefined") return null;
  if (client) return client;
  if (!KEY) return null;

  posthog.init(KEY, {
    api_host: HOST,
    cookieless_mode: "always",
    persistence: "memory",
    autocapture: true,
    capture_pageview: false,
    capture_pageleave: true,
    capture_heatmaps: true,
    capture_dead_clicks: true,
    capture_performance: { web_vitals: true, network_timing: true },
    capture_exceptions: true,
    rageclick: true,
    disable_session_recording: false,
  });

  client = posthog;
  return client;
}

export function capturePageview(url: string): void {
  const instance = initPosthog();
  if (!instance) return;
  instance.capture("$pageview", { $current_url: url });
}

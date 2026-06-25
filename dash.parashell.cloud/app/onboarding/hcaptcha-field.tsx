"use client";

import { useEffect, useRef, useState } from "react";
import { Skeleton } from "@/components/ui/skeleton";

type HcaptchaApi = {
  render: (
    container: HTMLElement,
    params: {
      sitekey: string;
      theme?: "dark" | "light";
      callback?: (token: string) => void;
      "expired-callback"?: () => void;
      "error-callback"?: () => void;
    },
  ) => string;
  reset: (widgetId?: string) => void;
  remove: (widgetId: string) => void;
};

declare global {
  interface Window {
    hcaptcha?: HcaptchaApi;
  }
}

const SCRIPT_ID = "hcaptcha-api-script";
const SCRIPT_SRC = "https://js.hcaptcha.com/1/api.js?render=explicit";

const readyCallbacks = new Set<() => void>();
let polling = false;

function flushReady(): void {
  for (const cb of readyCallbacks) {
    cb();
  }
  readyCallbacks.clear();
}

function pollForApi(): void {
  if (polling) {
    return;
  }
  polling = true;
  const start = Date.now();
  const tick = () => {
    if (window.hcaptcha) {
      polling = false;
      flushReady();
      return;
    }
    if (Date.now() - start > 20000) {
      polling = false;
      return;
    }
    window.setTimeout(tick, 100);
  };
  tick();
}

function loadHcaptchaScript(onReady: () => void): void {
  if (typeof window === "undefined") {
    return;
  }

  if (window.hcaptcha) {
    onReady();
    return;
  }

  readyCallbacks.add(onReady);

  const existing = document.getElementById(
    SCRIPT_ID,
  ) as HTMLScriptElement | null;

  if (!existing) {
    const script = document.createElement("script");
    script.id = SCRIPT_ID;
    script.src = SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.addEventListener("load", flushReady);
    script.addEventListener("error", flushReady);
    document.head.appendChild(script);
  }

  pollForApi();
}

export function HcaptchaField({
  siteKey,
  onVerifyAction,
  invalid,
}: {
  siteKey: string;
  onVerifyAction: (token: string) => void;
  invalid?: boolean;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const widgetIdRef = useRef<string | null>(null);
  const onVerifyRef = useRef(onVerifyAction);
  const [failed, setFailed] = useState(false);
  const [rendered, setRendered] = useState(false);

  useEffect(() => {
    onVerifyRef.current = onVerifyAction;
  }, [onVerifyAction]);

  useEffect(() => {
    let cancelled = false;

    const render = () => {
      if (
        cancelled ||
        !containerRef.current ||
        !window.hcaptcha ||
        widgetIdRef.current !== null
      ) {
        return;
      }
      widgetIdRef.current = window.hcaptcha.render(containerRef.current, {
        sitekey: siteKey,
        theme: "dark",
        callback: (token: string) => {
          setFailed(false);
          onVerifyRef.current(token);
        },
        "expired-callback": () => {
          setFailed(false);
          onVerifyRef.current("");
        },
        "error-callback": () => {
          setFailed(true);
          onVerifyRef.current("");
        },
      });
      setRendered(true);
    };

    loadHcaptchaScript(render);

    return () => {
      cancelled = true;
      if (widgetIdRef.current !== null && window.hcaptcha) {
        try {
          window.hcaptcha.remove(widgetIdRef.current);
        } catch {
          window.hcaptcha.reset(widgetIdRef.current);
        }
        widgetIdRef.current = null;
      }
    };
  }, [siteKey]);

  return (
    <div className="flex flex-col gap-1.5">
      <div className="relative min-h-[78px]">
        <div
          ref={containerRef}
          data-invalid={invalid || undefined}
          className="overflow-hidden data-[invalid]:ring-2 data-[invalid]:ring-destructive/40"
        />
        {!rendered && <Skeleton className="absolute inset-0 h-full w-full" />}
      </div>
      {failed && (
        <p className="text-xs text-destructive" aria-live="polite">
          The captcha failed to load. Refresh and try again.
        </p>
      )}
    </div>
  );
}

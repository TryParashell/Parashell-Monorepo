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
    onHcaptchaLoad?: () => void;
  }
}

const SCRIPT_ID = "hcaptcha-api-script";
const SCRIPT_SRC =
  "https://js.hcaptcha.com/1/api.js?render=explicit&onload=onHcaptchaLoad";

const readyCallbacks = new Set<() => void>();

function loadHcaptchaScript(onReady: () => void): void {
  if (typeof window === "undefined") {
    return;
  }

  if (window.hcaptcha) {
    onReady();
    return;
  }

  readyCallbacks.add(onReady);

  window.onHcaptchaLoad = () => {
    for (const cb of readyCallbacks) {
      cb();
    }
    readyCallbacks.clear();
  };

  if (document.getElementById(SCRIPT_ID)) {
    return;
  }

  const script = document.createElement("script");
  script.id = SCRIPT_ID;
  script.src = SCRIPT_SRC;
  script.async = true;
  script.defer = true;
  document.head.appendChild(script);
}

export function HcaptchaField({
  siteKey,
  onVerify,
  invalid,
  resetSignal,
}: {
  siteKey: string;
  onVerify: (token: string) => void;
  invalid?: boolean;
  resetSignal?: number;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const widgetIdRef = useRef<string | null>(null);
  const lastResetRef = useRef(resetSignal);
  const [failed, setFailed] = useState(false);
  const [rendered, setRendered] = useState(false);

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
          onVerify(token);
        },
        "expired-callback": () => {
          setFailed(false);
          onVerify("");
        },
        "error-callback": () => {
          setFailed(true);
          onVerify("");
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
  }, [siteKey, onVerify]);

  useEffect(() => {
    if (resetSignal === lastResetRef.current) {
      return;
    }
    lastResetRef.current = resetSignal;
    if (widgetIdRef.current !== null && window.hcaptcha) {
      window.hcaptcha.reset(widgetIdRef.current);
      setFailed(false);
      onVerify("");
    }
  }, [resetSignal, onVerify]);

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

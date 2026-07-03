import { parseSessionPayload, type ParashellSession } from "@/lib/auth/session";

type DesktopAuthBridge = {
  get: (callback: (payload: string) => void) => void;
  subscribe: (callback: (payload: string) => void) => void;
};

declare global {
  interface Window {
    parashellAuth?: DesktopAuthBridge;
  }
}

const READY_EVENT = "parashell-auth-ready";

function readBridge(
  bridge: DesktopAuthBridge,
  onSession: (session: ParashellSession | null) => void,
): void {
  bridge.get((payload) => {
    onSession(parseSessionPayload(payload));
  });
  bridge.subscribe((payload) => {
    onSession(parseSessionPayload(payload));
  });
}

export function subscribeToDesktopAuth(
  onSession: (session: ParashellSession | null) => void,
): () => void {
  if (typeof window === "undefined") {
    return () => {};
  }

  let active = true;

  if (window.parashellAuth) {
    readBridge(window.parashellAuth, (session) => {
      if (active) {
        onSession(session);
      }
    });
    return () => {
      active = false;
    };
  }

  const handleReady = () => {
    if (!active || !window.parashellAuth) {
      return;
    }
    readBridge(window.parashellAuth, (session) => {
      if (active) {
        onSession(session);
      }
    });
  };

  window.addEventListener(READY_EVENT, handleReady);
  return () => {
    active = false;
    window.removeEventListener(READY_EVENT, handleReady);
  };
}

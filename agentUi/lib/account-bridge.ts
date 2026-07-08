type ParashellAccountBridge = {
  manageAccount: () => void;
};

declare global {
  interface Window {
    parashellAccount?: ParashellAccountBridge;
  }
}

export function manageAccount(): boolean {
  if (typeof window === "undefined") {
    return false;
  }
  const bridge = window.parashellAccount;
  if (!bridge) {
    return false;
  }
  bridge.manageAccount();
  return true;
}

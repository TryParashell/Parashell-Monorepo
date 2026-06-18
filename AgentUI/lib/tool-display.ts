const TCONTROL_ICON_COUNT = 4;

export function formatToolName(toolName: string): string {
  return toolName
    .replace(/_/g, " ")
    .split(" ")
    .map((word) =>
      word.length > 0 ? word.charAt(0).toUpperCase() + word.slice(1) : word,
    )
    .join(" ");
}

function pickIconIndex(toolName: string): number {
  let hash = 0;
  for (let i = 0; i < toolName.length; i++) {
    hash = (hash * 31 + toolName.charCodeAt(i)) | 0;
  }
  return (Math.abs(hash) % TCONTROL_ICON_COUNT) + 1;
}

export function toolIconSrc(toolName: string): string {
  return `/ui-assets/icons/TControl-${pickIconIndex(toolName)}.svg`;
}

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

export function randomToolIconSrc(): string {
  const index = Math.floor(Math.random() * TCONTROL_ICON_COUNT) + 1;
  return `/ui-assets/icons/TControl-${index}.svg`;
}

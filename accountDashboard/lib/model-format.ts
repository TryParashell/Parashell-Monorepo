export function stripModelPrefix(model: string): string {
  return model.startsWith("openrouter/")
    ? model.slice("openrouter/".length)
    : model;
}

export function modelProvider(model: string): string {
  const stripped = stripModelPrefix(model);
  const slash = stripped.indexOf("/");
  return slash > 0 ? stripped.slice(0, slash) : stripped;
}

export function modelLabel(model: string): string {
  const stripped = stripModelPrefix(model);
  let result = "";
  for (let index = 0; index < stripped.length; index += 1) {
    const char = stripped[index];
    const previous = index > 0 ? stripped[index - 1] : "";
    const atBoundary =
      index === 0 ||
      previous === "-" ||
      previous === "/" ||
      previous === "_" ||
      (previous >= "0" && previous <= "9");
    result += atBoundary ? char.toUpperCase() : char;
  }
  return result.replace(/gpt/gi, "GPT").replace(/ai/gi, "AI");
}

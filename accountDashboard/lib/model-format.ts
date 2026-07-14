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
  return stripModelPrefix(model);
}

export type ModelContentPart =
  | { type: "text"; text: string }
  | { type: "image"; data: string; mediaType?: string }
  | { type: "file"; data: string; mediaType: string; filename?: string };

export type ModelContentEnvelope = {
  __aui_modelContent: ModelContentPart[];
  value: unknown;
};

export function isModelContentEnvelope(
  value: unknown,
): value is ModelContentEnvelope {
  return (
    typeof value === "object" &&
    value !== null &&
    Array.isArray(
      (value as { __aui_modelContent?: unknown }).__aui_modelContent,
    )
  );
}

export function unwrapModelContentEnvelope(output: unknown): {
  result: unknown;
  modelContent?: ModelContentPart[];
} {
  if (!isModelContentEnvelope(output)) {
    return { result: output };
  }
  return {
    result: output.value,
    modelContent: output.__aui_modelContent,
  };
}

export function toModelContentOutput(parts: ModelContentPart[]) {
  return {
    type: "content" as const,
    value: parts.map((part) => {
      if (part.type === "text") {
        return { type: "text" as const, text: part.text };
      }
      if (part.type === "image") {
        return {
          type: "image" as const,
          image: part.data,
          ...(part.mediaType ? { mediaType: part.mediaType } : {}),
        };
      }
      return {
        type: "file" as const,
        data: part.data,
        mediaType: part.mediaType,
        ...(part.filename ? { filename: part.filename } : {}),
      };
    }),
  };
}

function toJsonSafe(value: unknown): unknown {
  try {
    return JSON.parse(JSON.stringify(value ?? null));
  } catch {
    return null;
  }
}

export function genericEnvelopeToModelOutput({ output }: { output: unknown }) {
  const { result, modelContent } = unwrapModelContentEnvelope(output);
  if (modelContent) {
    return toModelContentOutput(modelContent);
  }
  return typeof result === "string"
    ? { type: "text" as const, value: result }
    : { type: "json" as const, value: toJsonSafe(result) };
}

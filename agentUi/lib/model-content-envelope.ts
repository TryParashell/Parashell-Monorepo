import { tcutsToonResponse } from "./mcp/tcuts-toon";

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

export function toModelContentOutput(text: string) {
  return {
    type: "content" as const,
    value: [{ type: "text" as const, text }],
  };
}

export function genericEnvelopeToModelOutput({ output }: { output: unknown }) {
  const { result } = unwrapModelContentEnvelope(output);
  return toModelContentOutput(tcutsToonResponse(result));
}

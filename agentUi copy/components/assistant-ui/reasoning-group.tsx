"use client";

import { memo, useRef, useState, type PropsWithChildren } from "react";
import { useAuiState } from "@assistant-ui/react";
import {
  ReasoningContent,
  ReasoningRoot,
  ReasoningText,
  ReasoningTrigger,
} from "@/components/assistant-ui/reasoning";

type ReasoningGroupByIndicesProps = PropsWithChildren<{
  indices: readonly number[];
}>;

function ReasoningGroupByIndicesImpl({
  indices,
  children,
}: ReasoningGroupByIndicesProps) {
  const lastIndex = indices[indices.length - 1];

  const isReasoningStreaming = useAuiState((s) => {
    if (s.message.status?.type !== "running") return false;
    return s.message.parts.length - 1 === lastIndex;
  });

  const startedAtRef = useRef<number | null>(null);
  const [durationSec, setDurationSec] = useState<number | undefined>(undefined);

  if (isReasoningStreaming && startedAtRef.current === null) {
    startedAtRef.current = Date.now();
  }

  const prevStreamingRef = useRef(isReasoningStreaming);
  if (
    prevStreamingRef.current &&
    !isReasoningStreaming &&
    startedAtRef.current !== null
  ) {
    const elapsed = Math.round((Date.now() - startedAtRef.current) / 1000);
    if (durationSec === undefined) {
      setDurationSec(elapsed);
    }
  }
  prevStreamingRef.current = isReasoningStreaming;

  return (
    <ReasoningRoot defaultOpen={false}>
      <ReasoningTrigger active={isReasoningStreaming} duration={durationSec} />
      <ReasoningContent aria-busy={isReasoningStreaming}>
        <ReasoningText>{children}</ReasoningText>
      </ReasoningContent>
    </ReasoningRoot>
  );
}

const ReasoningGroupByIndices = memo(ReasoningGroupByIndicesImpl);
ReasoningGroupByIndices.displayName = "ReasoningGroupByIndices";

export { ReasoningGroupByIndices };

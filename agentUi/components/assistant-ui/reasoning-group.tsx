"use client";

import { memo, type PropsWithChildren } from "react";
import { useAuiState } from "@assistant-ui/react";
import { useActiveDuration } from "@/hooks/use-active-duration";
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

  const duration = useActiveDuration(isReasoningStreaming);

  return (
    <ReasoningRoot defaultOpen={false}>
      <ReasoningTrigger active={isReasoningStreaming} duration={duration} />
      <ReasoningContent aria-busy={isReasoningStreaming}>
        <ReasoningText>{children}</ReasoningText>
      </ReasoningContent>
    </ReasoningRoot>
  );
}

const ReasoningGroupByIndices = memo(ReasoningGroupByIndicesImpl);
ReasoningGroupByIndices.displayName = "ReasoningGroupByIndices";

export { ReasoningGroupByIndices };

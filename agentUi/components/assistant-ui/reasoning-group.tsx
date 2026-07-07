"use client";

import {
  memo,
  useEffect,
  useRef,
  useState,
  type PropsWithChildren,
} from "react";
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
  const settledRef = useRef(false);
  const [durationSec, setDurationSec] = useState<number | undefined>(undefined);

  useEffect(() => {
    if (isReasoningStreaming) {
      startedAtRef.current ??= Date.now();
      return;
    }
    if (startedAtRef.current === null || settledRef.current) return;
    settledRef.current = true;
    setDurationSec(Math.round((Date.now() - startedAtRef.current) / 1000));
  }, [isReasoningStreaming]);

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

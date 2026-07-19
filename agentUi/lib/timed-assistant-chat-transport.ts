import { AssistantChatTransport } from "@assistant-ui/react-ai-sdk";
import type { ChatTransport, UIMessage, UIMessageChunk } from "ai";

import {
  addClientTimingToStream,
  type CompletedClientTiming,
} from "@/lib/chat-timing";

type AssistantTransportOptions = NonNullable<
  ConstructorParameters<typeof AssistantChatTransport<UIMessage>>[0]
>;

type TimedAssistantChatTransportOptions = AssistantTransportOptions & {
  onClientTiming?: (timing: CompletedClientTiming) => void;
};

export class TimedAssistantChatTransport extends AssistantChatTransport<UIMessage> {
  private readonly onClientTiming:
    | TimedAssistantChatTransportOptions["onClientTiming"]
    | undefined;

  constructor({
    onClientTiming,
    ...options
  }: TimedAssistantChatTransportOptions = {}) {
    super(options);
    this.onClientTiming = onClientTiming;
  }

  override async sendMessages(
    options: Parameters<ChatTransport<UIMessage>["sendMessages"]>[0],
  ): Promise<ReadableStream<UIMessageChunk>> {
    const startedAt = performance.now();
    const stream = await super.sendMessages(options);
    const onClientTiming = this.onClientTiming;

    return addClientTimingToStream(stream, {
      startedAt,
      onComplete: onClientTiming,
    });
  }
}

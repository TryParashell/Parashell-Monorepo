import "server-only";

const INTERNAL_SECRET_HEADER = "X-Internal-Billing-Secret";
const CHAT_ID_HEADER = "X-Parashell-Chat-Id";
const MESSAGE_ID_HEADER = "X-Parashell-Message-Id";

export function billingCorrelationHeaders(params: {
  chatId: string | null;
  messageId?: string | null;
}): Record<string, string> {
  const headers: Record<string, string> = {};
  const secret = process.env.INTERNAL_BILLING_SECRET?.trim();
  if (secret) {
    headers[INTERNAL_SECRET_HEADER] = secret;
  }
  if (params.chatId) {
    headers[CHAT_ID_HEADER] = params.chatId;
  }
  if (params.messageId) {
    headers[MESSAGE_ID_HEADER] = params.messageId;
  }
  return headers;
}

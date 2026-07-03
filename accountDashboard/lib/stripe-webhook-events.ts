import { getDb } from "@/lib/db";
import { stripeWebhookEvents } from "@/lib/schema";
import { eq } from "drizzle-orm";

export type WebhookClaim = "process" | "duplicate";

export async function claimWebhookEvent(
  eventId: string,
  eventType: string,
): Promise<WebhookClaim> {
  if (!eventId || !eventType) {
    throw new Error("eventId and eventType are required to claim an event");
  }

  const db = await getDb();

  const inserted = await db
    .insert(stripeWebhookEvents)
    .values({
      id: eventId,
      type: eventType,
      processed: false,
      receivedAt: new Date(),
    })
    .onConflictDoNothing({ target: stripeWebhookEvents.id })
    .returning({ id: stripeWebhookEvents.id });

  if (inserted.length > 0) {
    return "process";
  }

  const existing = await db
    .select({ processed: stripeWebhookEvents.processed })
    .from(stripeWebhookEvents)
    .where(eq(stripeWebhookEvents.id, eventId))
    .limit(1);

  return existing[0]?.processed ? "duplicate" : "process";
}

export async function markWebhookEventProcessed(
  eventId: string,
): Promise<void> {
  if (!eventId) {
    throw new Error("eventId is required to mark an event processed");
  }

  const db = await getDb();
  await db
    .update(stripeWebhookEvents)
    .set({ processed: true, processedAt: new Date() })
    .where(eq(stripeWebhookEvents.id, eventId));
}

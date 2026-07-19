import { and, eq } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { overageSettlements, type OverageSettlement } from "@/lib/schema";

export type SettlementStatus = "open" | "paid" | "voided" | "uncollectible";

export async function createOpenSettlement(params: {
  invoiceId: string;
  stripeCustomerId: string;
  cycleId: string | null;
  amountMicros: bigint;
}): Promise<void> {
  if (!params.invoiceId || !params.stripeCustomerId) {
    throw new Error("invoiceId and stripeCustomerId are required");
  }

  const db = await getDb();
  await db
    .insert(overageSettlements)
    .values({
      invoiceId: params.invoiceId,
      stripeCustomerId: params.stripeCustomerId,
      cycleId: params.cycleId,
      amountMicros: params.amountMicros,
      status: "open",
    })
    .onConflictDoNothing({ target: overageSettlements.invoiceId });
}

export async function getOpenSettlement(
  stripeCustomerId: string,
): Promise<OverageSettlement | null> {
  if (!stripeCustomerId) {
    return null;
  }

  const db = await getDb();
  const rows = await db
    .select()
    .from(overageSettlements)
    .where(
      and(
        eq(overageSettlements.stripeCustomerId, stripeCustomerId),
        eq(overageSettlements.status, "open"),
      ),
    )
    .limit(1);

  return rows[0] ?? null;
}

export async function hasOpenSettlement(
  stripeCustomerId: string,
): Promise<boolean> {
  return (await getOpenSettlement(stripeCustomerId)) !== null;
}

export async function markSettlementStatus(
  invoiceId: string,
  status: SettlementStatus,
): Promise<void> {
  if (!invoiceId) {
    return;
  }

  const db = await getDb();
  await db
    .update(overageSettlements)
    .set({ status, updatedAt: new Date() })
    .where(eq(overageSettlements.invoiceId, invoiceId));
}

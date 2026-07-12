import { getDb } from "@/lib/db";
import { users } from "@/lib/schema";
import { isNotNull } from "drizzle-orm";
import { getStripe } from "@/lib/stripe";
import { appendEntry, usdToMicros } from "@/lib/ledger";

async function stripeCreditBalanceUsd(
  stripeCustomerId: string,
): Promise<number> {
  const stripe = await getStripe();
  try {
    const summary = await stripe.billing.creditBalanceSummary.retrieve({
      customer: stripeCustomerId,
      filter: {
        type: "applicability_scope",
        applicability_scope: { price_type: "metered" },
      },
    });
    const balance = summary.balances?.[0];
    if (!balance) {
      return 0;
    }
    return (balance.available_balance.monetary?.value ?? 0) / 100;
  } catch (err) {
    console.error(
      `[backfill] Failed to read Stripe balance for ${stripeCustomerId}:`,
      err instanceof Error ? err.message : err,
    );
    return 0;
  }
}

async function main(): Promise<void> {
  const commit = process.argv.includes("--commit");

  const db = await getDb();
  const rows = await db
    .select({ stripeCustomerId: users.stripeCustomerId })
    .from(users)
    .where(isNotNull(users.stripeCustomerId));

  let seeded = 0;
  let skipped = 0;
  for (const row of rows) {
    const customerId = row.stripeCustomerId;
    if (!customerId) {
      continue;
    }
    const balanceUsd = await stripeCreditBalanceUsd(customerId);
    if (balanceUsd <= 0) {
      skipped += 1;
      continue;
    }
    console.log(
      `[backfill] ${customerId}: $${balanceUsd.toFixed(6)} ${
        commit ? "(seeding)" : "(dry run)"
      }`,
    );
    if (commit) {
      await appendEntry({
        stripeCustomerId: customerId,
        entryType: "adjustment",
        signedAmountMicros: usdToMicros(balanceUsd),
        idempotencyKey: `backfill_${customerId}`,
        metadata: { source: "cutover_backfill" },
      });
    }
    seeded += 1;
  }

  console.log(
    `[backfill] done: ${seeded} customer(s) ${
      commit ? "seeded" : "would be seeded"
    }, ${skipped} skipped (zero balance).`,
  );
  process.exit(0);
}

main().catch((err) => {
  console.error("[backfill] failed:", err);
  process.exit(1);
});

/**
 * One-time cutover backfill: seed the credit ledger from each customer's
 * current Stripe credit-grant balance so no balance is lost when the ledger
 * becomes the source of truth.
 *
 * Idempotent: each customer gets a single `adjustment` entry keyed
 * `backfill_<customer>`, so re-running never double-seeds. Run with the ledger
 * flag OFF (so getCreditBalance still reads Stripe) BEFORE flipping
 * BILLING_LEDGER_ENABLED on:
 *
 *   doppler run -- pnpm tsx scripts/backfill-ledger.ts            # dry run
 *   doppler run -- pnpm tsx scripts/backfill-ledger.ts --commit   # write
 */
import { getDb } from "@/lib/db";
import { users } from "@/lib/schema";
import { isNotNull } from "drizzle-orm";
import { getCreditBalance } from "@/lib/credits";
import { appendEntry, usdToMicros } from "@/lib/ledger";

async function main(): Promise<void> {
  const commit = process.argv.includes("--commit");
  if (process.env.BILLING_LEDGER_ENABLED) {
    console.warn(
      "[backfill] BILLING_LEDGER_ENABLED is set; getCreditBalance would read the ledger, not Stripe. Unset it for an accurate backfill.",
    );
  }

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
    const balanceUsd = await getCreditBalance(customerId);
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

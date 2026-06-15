import { withAuth } from "@workos-inc/authkit-nextjs";
import { getUserByWorkosId } from "@/lib/user";
import { getCreditBalance } from "@/lib/credits";
import { getSubscriptionState } from "@/lib/subscription";
import { PLANS } from "@/lib/plans";
import { SubscriptionCards } from "@/components/subscription-cards";

export default async function BillingPage() {
  const { user } = await withAuth({ ensureSignedIn: true });
  const dbUser = await getUserByWorkosId(user.id);

  const stripeCustomerId = dbUser?.stripeCustomerId ?? null;
  const subscription = await getSubscriptionState(stripeCustomerId);
  const currentPlan = subscription.planSlug;
  const subscriptionStatus = subscription.status;
  const creditBalance = stripeCustomerId
    ? await getCreditBalance(stripeCustomerId)
    : 0;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Billing</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Manage your subscription and billing details.
        </p>
      </div>
      <div className="flex items-center gap-4 rounded-lg border border-border bg-muted/50 p-4">
        <div>
          <p className="text-sm text-muted-foreground">Credit Balance</p>
          <p className="text-2xl font-bold text-foreground">
            ${creditBalance.toFixed(2)}
          </p>
        </div>
        {subscription.currentPeriodEnd && (
          <div className="ml-auto text-right">
            <p className="text-sm text-muted-foreground">
              {subscription.cancelAtPeriodEnd
                ? "Plan ends"
                : "Current period ends"}
            </p>
            <p className="text-sm font-medium text-foreground">
              {subscription.currentPeriodEnd.toLocaleDateString("en-US", {
                month: "long",
                day: "numeric",
                year: "numeric",
              })}
            </p>
          </div>
        )}
      </div>
      <SubscriptionCards
        plans={PLANS}
        currentPlan={currentPlan}
        subscriptionStatus={subscriptionStatus}
        stripeCustomerId={stripeCustomerId}
      />
    </div>
  );
}

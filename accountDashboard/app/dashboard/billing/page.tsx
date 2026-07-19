import { withAuth } from "@workos-inc/authkit-nextjs";
import { getUserByWorkosId } from "@/lib/user";
import { getBillingOverview } from "@/lib/billing-overview";
import { PLANS, planAllowsOverages } from "@/lib/plans";
import { SubscriptionCards } from "@/components/subscription-cards";
import { BillingUsageSummary } from "@/components/billing-usage-summary";
import { UpcomingInvoiceCard } from "@/components/upcoming-invoice-card";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { PortalLinkButton } from "@/components/portal-link-button";

export default async function BillingPage() {
  const { user } = await withAuth({ ensureSignedIn: true });
  const dbUser = await getUserByWorkosId(user.id);

  const stripeCustomerId = dbUser?.stripeCustomerId ?? null;
  const overview = await getBillingOverview({
    stripeCustomerId,
    overagesEnabled: dbUser?.overagesEnabled ?? false,
    overageLimitMicros: dbUser?.monthlyOverageLimitMicros ?? null,
  });

  const { subscription } = overview;
  const overagesEnabled = Boolean(
    overview.overagesEnabled &&
    subscription.isActive &&
    planAllowsOverages(subscription.planSlug),
  );

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Billing</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Manage your subscription, usage, and invoices.
        </p>
      </div>

      {overview.delinquency.isDelinquent && (
        <Alert variant="destructive">
          <AlertTitle>On-demand usage paused</AlertTitle>
          <AlertDescription className="flex flex-col items-start gap-3">
            <span>
              {overview.delinquency.reason === "unpaid_threshold_invoice"
                ? "An outstanding usage invoice needs to be paid before on-demand usage can resume."
                : "Your subscription payment is past due. Update your payment method to resume on-demand usage."}
            </span>
            <PortalLinkButton label="Manage billing" />
          </AlertDescription>
        </Alert>
      )}

      <BillingUsageSummary
        creditBalanceUsd={overview.creditBalanceUsd}
        overageUsedUsd={overview.overageUsedUsd}
        overageLimitUsd={overview.overageLimitUsd}
        overagesEnabled={overagesEnabled}
        planName={subscription.planSlug}
        periodEnd={subscription.currentPeriodEnd}
        cancelAtPeriodEnd={subscription.cancelAtPeriodEnd}
      />

      <UpcomingInvoiceCard
        invoice={overview.upcomingInvoice}
        canManage={
          Boolean(stripeCustomerId) &&
          subscription.isActive &&
          subscription.planSlug !== "free"
        }
      />

      <SubscriptionCards
        plans={PLANS}
        currentPlan={subscription.planSlug}
        subscriptionStatus={subscription.status}
        stripeCustomerId={stripeCustomerId}
      />
    </div>
  );
}

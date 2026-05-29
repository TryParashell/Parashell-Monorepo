"use client";

import { Check, ArrowUp, ArrowDown } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { Plan } from "@/lib/plans";

const PLAN_ORDER = ["free", "pro", "power", "ultra"];

function getPlanIndex(slug: string): number {
  return PLAN_ORDER.indexOf(slug);
}

function getPreviousPlanName(slug: string, plans: Plan[]): string | null {
  const idx = getPlanIndex(slug);
  if (idx <= 0) return null;
  const prevSlug = PLAN_ORDER[idx - 1];
  const prev = plans.find((p) => p.slug === prevSlug);
  return prev?.name ?? null;
}

function buildCheckoutUrl(plan: Plan): string {
  const params = new URLSearchParams();
  params.set("priceId", plan.stripePriceId);
  return `/api/checkout?${params.toString()}`;
}

function buildPlanChangeUrl(plan: Plan): string {
  const params = new URLSearchParams();
  params.set("priceId", plan.stripePriceId);
  return `/api/checkout/change?${params.toString()}`;
}

export function SubscriptionCards({
  plans,
  currentPlan,
  subscriptionStatus,
  stripeCustomerId,
}: {
  plans: Plan[];
  currentPlan: string;
  subscriptionStatus: string | null;
  stripeCustomerId: string | null;
}) {
  const isSubscriptionActive =
    subscriptionStatus === "active" || subscriptionStatus === "trialing";
  const isOnFreePlan = currentPlan === "free";
  const currentPlanIndex = getPlanIndex(currentPlan);

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4 items-stretch">
      {plans.map((plan) => {
        const isCurrentPlan = currentPlan === plan.slug;
        const isFree = plan.slug === "free";
        const previousPlanName = getPreviousPlanName(plan.slug, plans);
        const planIndex = getPlanIndex(plan.slug);
        const isUpgrade = planIndex > currentPlanIndex;
        const isDowngrade = planIndex < currentPlanIndex;

        let buttonLabel = "Subscribe";
        let buttonDisabled = false;
        let buttonHref: string | null = null;
        let buttonIcon: React.ReactNode = null;

        if (isCurrentPlan) {
          if (!isFree && isSubscriptionActive && stripeCustomerId) {
            buttonLabel = "Manage Subscription";
            buttonHref = "/api/portal";
          } else {
            buttonLabel = "Current Plan";
            buttonDisabled = true;
          }
        } else if (isOnFreePlan) {
          if (isFree) {
            buttonLabel = "Current Plan";
            buttonDisabled = true;
          } else {
            buttonLabel = "Upgrade";
            buttonIcon = <ArrowUp className="mr-1.5 size-4" />;
            buttonHref = buildCheckoutUrl(plan);
          }
        } else if (isSubscriptionActive && stripeCustomerId) {
          if (isUpgrade) {
            buttonLabel = "Upgrade";
            buttonIcon = <ArrowUp className="mr-1.5 size-4" />;
            buttonHref = buildPlanChangeUrl(plan);
          } else if (isDowngrade) {
            buttonLabel = "Downgrade";
            buttonIcon = <ArrowDown className="mr-1.5 size-4" />;
            buttonHref = buildPlanChangeUrl(plan);
          }
        } else {
          if (isFree) {
            buttonLabel = "Current Plan";
            buttonDisabled = true;
          } else {
            buttonLabel = "Subscribe";
            buttonHref = buildCheckoutUrl(plan);
          }
        }

        const showGreenBorder = isCurrentPlan && isSubscriptionActive;

        return (
          <Card
            key={plan.slug}
            className={`flex h-full flex-col${
              showGreenBorder
                ? " ring-2 ring-emerald-500"
                : plan.highlighted && !isCurrentPlan
                  ? " ring-2 ring-primary"
                  : ""
            }`}
          >
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>{plan.name}</CardTitle>
                {isCurrentPlan && (
                  <Badge className="bg-emerald-500/15 text-emerald-500 hover:bg-emerald-500/15">
                    Current
                  </Badge>
                )}
                {plan.highlighted && !isCurrentPlan && (
                  <Badge>Popular</Badge>
                )}
              </div>
              <div>
                {isFree ? (
                  <span className="text-2xl font-bold text-foreground">Free</span>
                ) : (
                  <span>
                    <span className="text-2xl font-bold text-foreground">
                      ${plan.price}
                    </span>
                    <span className="text-muted-foreground">/mo</span>
                  </span>
                )}
              </div>
            </CardHeader>
            <CardContent className="flex flex-1 flex-col">
              <p className="mb-3 text-xs font-medium text-muted-foreground">
                {isFree
                  ? "Includes"
                  : `Everything in ${previousPlanName}, plus:`}
              </p>
              <ul className="flex flex-col gap-2.5">
                {plan.features.map((feature, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm">
                    <Check className="mt-0.5 size-4 shrink-0 text-primary" />
                    <span>{feature}</span>
                  </li>
                ))}
              </ul>
              <div className="min-h-[5px] flex-1" />
            </CardContent>
            <CardFooter>
              {buttonHref ? (
                <Button
                  className="w-full"
                  variant={
                    isCurrentPlan
                      ? "outline"
                      : isUpgrade
                        ? "default"
                        : "outline"
                  }
                  render={<a href={buttonHref} />}
                >
                  {buttonIcon}
                  {buttonLabel}
                </Button>
              ) : (
                <Button
                  className="w-full"
                  variant="outline"
                  disabled={buttonDisabled}
                >
                  {buttonLabel}
                </Button>
              )}
            </CardFooter>
          </Card>
        );
      })}
    </div>
  );
}

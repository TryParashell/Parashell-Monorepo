import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Button } from "@/components/ui/button";

function formatUsd(value: number): string {
  return `$${value.toFixed(2)}`;
}

function formatDate(date: Date | null): string | null {
  if (!date) {
    return null;
  }
  return date.toLocaleDateString("en-US", {
    month: "long",
    day: "numeric",
    year: "numeric",
  });
}

type BillingUsageSummaryProps = {
  creditBalanceUsd: number;
  overageUsedUsd: number;
  overageLimitUsd: number | null;
  overagesEnabled: boolean;
  planName: string;
  periodEnd: Date | null;
  cancelAtPeriodEnd: boolean;
};

export function BillingUsageSummary({
  creditBalanceUsd,
  overageUsedUsd,
  overageLimitUsd,
  overagesEnabled,
  planName,
  periodEnd,
  cancelAtPeriodEnd,
}: BillingUsageSummaryProps) {
  const periodLabel = formatDate(periodEnd);
  const limitPct =
    overageLimitUsd && overageLimitUsd > 0
      ? Math.min(Math.round((overageUsedUsd / overageLimitUsd) * 100), 100)
      : 0;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <CardTitle>Current usage</CardTitle>
          <Badge
            variant={overagesEnabled ? "default" : "secondary"}
            className="capitalize"
          >
            On-demand {overagesEnabled ? "on" : "off"}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div className="rounded-lg border border-border p-4">
            <p className="text-sm text-muted-foreground">Credit balance</p>
            <p className="mt-1 text-2xl font-bold text-foreground">
              {formatUsd(creditBalanceUsd)}
            </p>
            <p className="mt-1 text-xs text-muted-foreground capitalize">
              {planName} plan
            </p>
          </div>
          <div className="rounded-lg border border-border p-4">
            <p className="text-sm text-muted-foreground">
              On-demand used this cycle
            </p>
            <p className="mt-1 text-2xl font-bold text-foreground">
              {formatUsd(overageUsedUsd)}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              Billed on your next invoice
            </p>
          </div>
          <div className="rounded-lg border border-border p-4">
            <p className="text-sm text-muted-foreground">
              {cancelAtPeriodEnd ? "Plan ends" : "Current period ends"}
            </p>
            <p className="mt-1 text-2xl font-bold text-foreground">
              {periodLabel ?? "—"}
            </p>
          </div>
        </div>

        {overagesEnabled && overageLimitUsd !== null && (
          <div className="space-y-2">
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted-foreground">
                On-demand spend limit
              </span>
              <span className="font-medium text-foreground">
                {formatUsd(overageUsedUsd)} of {formatUsd(overageLimitUsd)}
              </span>
            </div>
            <Progress value={limitPct} />
            <p className="text-xs text-muted-foreground">
              Requests stop once you reach your monthly spend limit. Change it
              in{" "}
              <Button
                variant="link"
                size="sm"
                className="h-auto p-0"
                render={<Link href="/dashboard/settings" />}
              >
                settings
              </Button>
              .
            </p>
          </div>
        )}

        {overagesEnabled && overageLimitUsd === null && (
          <p className="text-sm text-muted-foreground">
            No on-demand spend limit set. Set one in{" "}
            <Button
              variant="link"
              size="sm"
              className="h-auto p-0"
              render={<Link href="/dashboard/settings" />}
            >
              settings
            </Button>{" "}
            to cap monthly overage charges.
          </p>
        )}
      </CardContent>
    </Card>
  );
}

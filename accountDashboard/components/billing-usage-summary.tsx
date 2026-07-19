import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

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
  planName: string;
  periodEnd: Date | null;
  cancelAtPeriodEnd: boolean;
};

export function BillingUsageSummary({
  creditBalanceUsd,
  planName,
  periodEnd,
  cancelAtPeriodEnd,
}: BillingUsageSummaryProps) {
  const periodLabel = formatDate(periodEnd);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Current usage</CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2">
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
              {cancelAtPeriodEnd ? "Plan ends" : "Current period ends"}
            </p>
            <p className="mt-1 text-2xl font-bold text-foreground">
              {periodLabel ?? "—"}
            </p>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

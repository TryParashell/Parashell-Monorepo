"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";

type OverageSettlementPanelProps = {
  overageUsedUsd: number;
  initialPending: boolean;
};

type SettlementResponse =
  | {
      status: "issued";
      invoiceId: string;
      amountDueUsd: number;
      hostedInvoiceUrl: string | null;
      paid: boolean;
    }
  | { status: "pending"; invoiceId: string }
  | { status: "nothing_to_settle" };

function formatUsd(value: number): string {
  return `$${value.toFixed(2)}`;
}

async function postSettle(): Promise<SettlementResponse> {
  const response = await fetch("/api/settings/overages/settle", {
    method: "POST",
    headers: { "content-type": "application/json" },
  });
  if (!response.ok) {
    const data = (await response.json().catch(() => null)) as {
      error?: string;
    } | null;
    throw new Error(data?.error ?? "Request failed");
  }
  return (await response.json()) as SettlementResponse;
}

export function OverageSettlementPanel({
  overageUsedUsd,
  initialPending,
}: OverageSettlementPanelProps) {
  const router = useRouter();
  const [pending, setPending] = useState(initialPending);
  const [hostedInvoiceUrl, setHostedInvoiceUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, startTransition] = useTransition();

  function handleSettle() {
    setError(null);
    startTransition(async () => {
      try {
        const result = await postSettle();
        if (result.status === "issued") {
          setHostedInvoiceUrl(result.hostedInvoiceUrl);
          setPending(!result.paid);
        } else if (result.status === "pending") {
          setPending(true);
        }
        router.refresh();
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Failed to issue invoice",
        );
      }
    });
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Settle overage now</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {pending ? (
          <Alert>
            <AlertTitle>Payment in progress</AlertTitle>
            <AlertDescription className="flex flex-col items-start gap-3">
              <span>
                Your overage invoice has been issued. All usage is paused until
                it&apos;s paid. Once payment clears, your overage resets and
                usage resumes automatically.
              </span>
              {hostedInvoiceUrl && (
                <Button
                  render={
                    <a
                      href={hostedInvoiceUrl}
                      target="_blank"
                      rel="noreferrer"
                    />
                  }
                >
                  Complete payment
                </Button>
              )}
            </AlertDescription>
          </Alert>
        ) : overageUsedUsd <= 0 ? (
          <p className="text-sm text-muted-foreground">
            You have no on-demand usage to settle this cycle. Overage is billed
            automatically on your regular invoice.
          </p>
        ) : (
          <>
            <p className="text-sm text-muted-foreground">
              Pay for the {formatUsd(overageUsedUsd)} of on-demand usage
              you&apos;ve accrued this cycle right now instead of waiting for
              your next invoice. Usage is paused until the invoice is paid; once
              it clears, your overage resets and you can keep going.
            </p>
            <Button onClick={handleSettle} disabled={isSubmitting}>
              {isSubmitting && <Spinner className="mr-2 size-4" />}
              Pay {formatUsd(overageUsedUsd)} now
            </Button>
          </>
        )}
        {error && (
          <Alert variant="destructive">
            <AlertTitle>Could not issue invoice</AlertTitle>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

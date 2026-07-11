"use client";

import { useState, useTransition } from "react";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

type OveragesCardProps = {
  initialEnabled: boolean;
  canManage: boolean;
  planName: string;
};

export function OveragesCard({
  initialEnabled,
  canManage,
  planName,
}: OveragesCardProps) {
  const [enabled, setEnabled] = useState(initialEnabled);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  function handleChange(next: boolean) {
    setError(null);
    const previous = enabled;
    setEnabled(next);

    startTransition(async () => {
      try {
        const response = await fetch("/api/settings/overages", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ enabled: next }),
        });

        if (!response.ok) {
          const data = (await response.json().catch(() => null)) as {
            error?: string;
          } | null;
          setEnabled(previous);
          setError(data?.error ?? "Failed to update overages preference");
          return;
        }

        const data = (await response.json()) as { overagesEnabled: boolean };
        setEnabled(data.overagesEnabled);
      } catch {
        setEnabled(previous);
        setError("Failed to update overages preference");
      }
    });
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Usage overages</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {canManage ? (
          <>
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1">
                <Label htmlFor="overages-toggle">Enable pay-as-you-go</Label>
                <p className="text-sm text-muted-foreground">
                  When your monthly credits run out, keep going and pay for
                  additional usage at cost. Overage usage is billed through
                  Stripe at the end of your billing cycle. With this off,
                  requests stop once your credits are used up.
                </p>
              </div>
              <Switch
                id="overages-toggle"
                checked={enabled}
                onCheckedChange={handleChange}
                disabled={pending}
              />
            </div>
            {error && (
              <Alert variant="destructive">
                <AlertTitle>Could not save</AlertTitle>
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}
          </>
        ) : (
          <Alert>
            <AlertTitle>Not available on the {planName} plan</AlertTitle>
            <AlertDescription className="flex flex-col items-start gap-3">
              <span>
                Pay-as-you-go overages are available on paid plans. Upgrade to
                keep working past your included credits.
              </span>
              <Button
                className="no-underline hover:text-primary-foreground"
                render={<Link href="/dashboard/billing" />}
              >
                View plans
              </Button>
            </AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}

"use client";

import { useState, useTransition } from "react";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

type OveragesCardProps = {
  initialEnabled: boolean;
  initialLimitUsd: number | null;
  canManage: boolean;
  planName: string;
};

type OveragesResponse = {
  overagesEnabled: boolean;
  monthlyLimitUsd: number | null;
};

export function OveragesCard({
  initialEnabled,
  initialLimitUsd,
  canManage,
  planName,
}: OveragesCardProps) {
  const [enabled, setEnabled] = useState(initialEnabled);
  const [savedLimit, setSavedLimit] = useState<number | null>(initialLimitUsd);
  const [limitInput, setLimitInput] = useState(
    initialLimitUsd !== null ? String(initialLimitUsd) : "",
  );
  const [error, setError] = useState<string | null>(null);
  const [limitError, setLimitError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();
  const [limitPending, startLimitTransition] = useTransition();

  async function post(body: {
    enabled: boolean;
    monthlyLimitUsd?: number | null;
  }): Promise<OveragesResponse> {
    const response = await fetch("/api/settings/overages", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!response.ok) {
      const data = (await response.json().catch(() => null)) as {
        error?: string;
      } | null;
      throw new Error(data?.error ?? "Request failed");
    }
    return (await response.json()) as OveragesResponse;
  }

  function handleToggle(next: boolean) {
    setError(null);
    const previous = enabled;
    setEnabled(next);
    startTransition(async () => {
      try {
        const data = await post({ enabled: next });
        setEnabled(data.overagesEnabled);
      } catch (err) {
        setEnabled(previous);
        setError(
          err instanceof Error
            ? err.message
            : "Failed to update overages preference",
        );
      }
    });
  }

  function saveLimit(next: number | null) {
    setLimitError(null);
    startLimitTransition(async () => {
      try {
        const data = await post({ enabled, monthlyLimitUsd: next });
        setSavedLimit(data.monthlyLimitUsd);
        setLimitInput(
          data.monthlyLimitUsd !== null ? String(data.monthlyLimitUsd) : "",
        );
      } catch (err) {
        setLimitError(
          err instanceof Error ? err.message : "Failed to update spend limit",
        );
      }
    });
  }

  function handleSaveLimit() {
    const trimmed = limitInput.trim();
    if (trimmed.length === 0) {
      saveLimit(null);
      return;
    }
    const parsed = Number(trimmed);
    if (!Number.isFinite(parsed) || parsed < 0) {
      setLimitError("Enter a non-negative dollar amount, or clear to remove.");
      return;
    }
    saveLimit(Math.round(parsed * 100) / 100);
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
                onCheckedChange={handleToggle}
                disabled={pending}
              />
            </div>
            {error && (
              <Alert variant="destructive">
                <AlertTitle>Could not save</AlertTitle>
                <AlertDescription>{error}</AlertDescription>
              </Alert>
            )}

            {enabled && (
              <>
                <Separator />
                <div className="space-y-3">
                  <div className="space-y-1">
                    <Label htmlFor="spend-limit">Monthly spend limit</Label>
                    <p className="text-sm text-muted-foreground">
                      Cap how much on-demand usage you can be charged per
                      billing cycle. Requests stop once you hit this limit.
                      Leave empty for no limit.
                    </p>
                  </div>
                  <div className="flex items-end gap-2">
                    <div className="relative w-40">
                      <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-sm text-muted-foreground">
                        $
                      </span>
                      <Input
                        id="spend-limit"
                        inputMode="decimal"
                        placeholder="No limit"
                        className="pl-6"
                        value={limitInput}
                        onChange={(e) => setLimitInput(e.target.value)}
                        disabled={limitPending}
                      />
                    </div>
                    <Button onClick={handleSaveLimit} disabled={limitPending}>
                      Save limit
                    </Button>
                    {savedLimit !== null && (
                      <Button
                        variant="ghost"
                        onClick={() => saveLimit(null)}
                        disabled={limitPending}
                      >
                        Remove
                      </Button>
                    )}
                  </div>
                  <p className="text-sm text-muted-foreground">
                    {savedLimit !== null
                      ? `Current limit: $${savedLimit.toFixed(2)} per cycle.`
                      : "No spend limit set — on-demand usage is uncapped."}
                  </p>
                  {limitError && (
                    <Alert variant="destructive">
                      <AlertTitle>Could not save</AlertTitle>
                      <AlertDescription>{limitError}</AlertDescription>
                    </Alert>
                  )}
                </div>
              </>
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

"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { ShieldCheck, ShieldX } from "lucide-react";

export function ConsentForm({
  redirectUri,
  codeChallenge,
  codeChallengeMethod,
  state,
  appHost,
  userEmail,
}: {
  redirectUri: string;
  codeChallenge: string;
  codeChallengeMethod: string;
  state: string | null;
  appHost: string;
  userEmail: string;
}) {
  const [status, setStatus] = useState<"idle" | "authorizing" | "denied" | "error">("idle");
  const [errorMessage, setErrorMessage] = useState("");

  async function handleAuthorize() {
    setStatus("authorizing");

    try {
      const response = await fetch("/api/authenticator/authorize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          redirect_uri: redirectUri,
          code_challenge: codeChallenge,
          code_challenge_method: codeChallengeMethod,
          state,
        }),
      });

      if (!response.ok) {
        const data = await response.json();
        setErrorMessage(data.error_description ?? "Authorization failed");
        setStatus("error");
        return;
      }

      const data = await response.json();
      window.location.href = data.redirect_uri;
    } catch {
      setErrorMessage("An unexpected error occurred. Please try again.");
      setStatus("error");
    }
  }

  function handleDeny() {
    setStatus("denied");
    try {
      const denyUrl = new URL(redirectUri);
      denyUrl.searchParams.set("error", "access_denied");
      denyUrl.searchParams.set("error_description", "The user denied the authorization request");
      if (state) {
        denyUrl.searchParams.set("state", state);
      }
      window.location.href = denyUrl.toString();
    } catch {
      setErrorMessage("Failed to redirect back to the application.");
      setStatus("error");
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-primary/10">
            <ShieldCheck className="h-7 w-7 text-primary" />
          </div>
          <CardTitle className="text-xl">Authorize Application</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-center text-sm text-muted-foreground">
            An application at <span className="font-medium text-foreground">{appHost}</span> is
            requesting access to your Parashell account.
          </p>

          <div className="rounded-lg border border-border bg-muted/50 p-4 space-y-2">
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted-foreground">Signed in as</span>
              <span className="font-medium text-foreground">{userEmail}</span>
            </div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted-foreground">Redirecting to</span>
              <span className="max-w-[220px] truncate font-mono text-xs text-foreground">{appHost}</span>
            </div>
          </div>

          <p className="text-center text-xs text-muted-foreground">
            This will share your user identity with the application. Only authorize applications you trust.
          </p>

          {status === "error" && (
            <div className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-center text-sm text-destructive">
              {errorMessage}
            </div>
          )}
        </CardContent>
        <CardFooter className="flex gap-3">
          <Button
            variant="outline"
            className="flex-1"
            onClick={handleDeny}
            disabled={status === "authorizing"}
          >
            <ShieldX className="mr-1.5 h-4 w-4" />
            Deny
          </Button>
          <Button
            className="flex-1"
            onClick={handleAuthorize}
            disabled={status === "authorizing"}
          >
            {status === "authorizing" ? "Authorizing…" : "Authorize"}
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}

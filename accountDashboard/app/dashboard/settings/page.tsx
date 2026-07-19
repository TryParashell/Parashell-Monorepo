import { withAuth } from "@workos-inc/authkit-nextjs";
import Link from "next/link";
import {
  differenceInDays,
  differenceInMonths,
  differenceInYears,
} from "date-fns";
import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState, cycleIdFor } from "@/lib/subscription";
import { getUnsettledOverageMicros, microsToUsd } from "@/lib/ledger";
import { hasOpenSettlement } from "@/lib/overage-settlements";
import { listCountries } from "@/lib/countries";
import { listDeviceSessions } from "@/lib/sessions";
import { ProfileAvatar } from "@/components/profile-avatar";
import { ProfileForm } from "./profile-form";
import { OveragesCard } from "./overages-card";
import { OverageSettlementPanel } from "./overage-settlement-panel";
import { planAllowsOverages } from "@/lib/plans";
import { DevicesTable } from "@/components/devices-table";
import { SignOutCurrentButton } from "@/components/sign-out-current-button";
import { SignOutAllSessionsButton } from "@/components/sign-out-all-sessions-button";
import { DeleteAccountDialog } from "@/components/delete-account-dialog";
import { Highlighter } from "@/components/ui/highlighter";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";

export default async function SettingsPage() {
  const { user, sessionId, accessToken } = await withAuth({
    ensureSignedIn: true,
  });
  const dbUser = await getUserByWorkosId(user.id);

  const firstName = dbUser?.firstName ?? user.firstName ?? "";
  const lastName = dbUser?.lastName ?? user.lastName ?? "";
  const country = dbUser?.country ?? "";

  const initials =
    `${firstName.charAt(0)}${lastName.charAt(0)}`.toUpperCase() || "?";

  const countries = listCountries();

  const subscription = await getSubscriptionState(
    dbUser?.stripeCustomerId ?? null,
  );
  const planName = subscription.planSlug;
  const renewalDate = subscription.currentPeriodEnd
    ? subscription.currentPeriodEnd.toLocaleDateString("en-US", {
        month: "long",
        day: "numeric",
        year: "numeric",
      })
    : "—";
  const memberSince = dbUser?.createdAt
    ? dbUser.createdAt.toLocaleDateString("en-US", {
        month: "long",
        year: "numeric",
      })
    : "Unknown";

  let tenure: { value: number; unit: string } | null = null;
  if (dbUser?.createdAt) {
    const now = new Date();
    const created = dbUser.createdAt;
    const years = differenceInYears(now, created);
    const months = differenceInMonths(now, created);
    const days = differenceInDays(now, created);
    if (years >= 1) {
      tenure = { value: years, unit: years === 1 ? "year" : "years" };
    } else if (months >= 1) {
      tenure = { value: months, unit: months === 1 ? "month" : "months" };
    } else {
      tenure = { value: days, unit: days === 1 ? "day" : "days" };
    }
  }

  const deviceSessions = await listDeviceSessions(accessToken);

  const canManageOverages =
    subscription.isActive && planAllowsOverages(subscription.planSlug);

  let settlementPending = false;
  let unsettledOverageUsd = 0;
  if (dbUser?.stripeCustomerId) {
    const [unsettledMicros, openSettlement] = await Promise.all([
      getUnsettledOverageMicros(
        dbUser.stripeCustomerId,
        cycleIdFor(subscription),
      ),
      hasOpenSettlement(dbUser.stripeCustomerId),
    ]);
    unsettledOverageUsd = microsToUsd(unsettledMicros);
    settlementPending = openSettlement;
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Settings</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Manage your account details.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Profile</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="flex items-center gap-4">
            <ProfileAvatar
              email={user.email}
              profilePictureUrl={user.profilePictureUrl}
              name={`${firstName} ${lastName}`.trim()}
              initials={initials}
              className="size-16"
              fallbackClassName="text-lg"
            />
            <div>
              <p className="text-lg font-medium text-foreground">
                {firstName} {lastName}
              </p>
              <p className="text-sm text-muted-foreground">{user.email}</p>
            </div>
          </div>
          <Separator />
          <ProfileForm
            firstName={firstName}
            lastName={lastName}
            country={country}
            countries={countries}
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-lg border border-border p-4">
              <p className="text-sm text-muted-foreground">Plan</p>
              <Button
                variant="ghost"
                size="sm"
                className="-ml-2.5 mt-1 capitalize"
                render={<Link href="/dashboard/billing" />}
              >
                {planName}
              </Button>
              <p className="mt-2 text-sm text-muted-foreground">
                Renewal date: {renewalDate}
              </p>
            </div>
            <div className="rounded-lg border border-border p-4">
              <p className="text-sm text-muted-foreground">
                Using Parashell since
              </p>
              <p className="mt-1 text-sm font-medium text-foreground">
                {memberSince}
              </p>
              {tenure && (
                <p className="mt-2 text-lg">
                  That&apos;s{" "}
                  <span className="text-primary">
                    <Highlighter action="underline" color="currentColor">
                      {tenure.value} {tenure.unit}
                    </Highlighter>
                  </span>
                  !
                </p>
              )}
            </div>
          </div>
        </CardContent>
      </Card>
      <OveragesCard
        initialEnabled={dbUser?.overagesEnabled ?? false}
        initialLimitUsd={
          dbUser?.monthlyOverageLimitMicros != null
            ? Number(dbUser.monthlyOverageLimitMicros) / 1_000_000
            : null
        }
        canManage={canManageOverages}
        planName={planName}
      />
      {(canManageOverages || settlementPending) && (
        <OverageSettlementPanel
          overageUsedUsd={unsettledOverageUsd}
          initialPending={settlementPending}
        />
      )}
      <Card>
        <CardHeader>
          <CardTitle>Devices</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <DevicesTable
            sessions={deviceSessions}
            currentSessionId={sessionId}
          />
          <Separator />
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-sm font-medium text-foreground">Sessions</p>
              <p className="text-sm text-muted-foreground">
                Sign out of this device or every device signed in to your
                account.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <SignOutCurrentButton />
              <SignOutAllSessionsButton />
            </div>
          </div>
        </CardContent>
      </Card>
      <Card className="border-destructive/40">
        <CardHeader>
          <CardTitle className="text-destructive">Delete account</CardTitle>
          <CardDescription>
            Permanently delete your account and erase your data, billing
            records, and login from Parashell, WorkOS, and Stripe. This cannot
            be undone.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DeleteAccountDialog />
        </CardContent>
      </Card>
    </div>
  );
}

import { withAuth } from "@workos-inc/authkit-nextjs";
import Link from "next/link";
import { getUserByWorkosId } from "@/lib/user";
import { getSubscriptionState } from "@/lib/subscription";
import { listCountries } from "@/lib/countries";
import { ProfileAvatar } from "@/components/profile-avatar";
import { ProfileForm } from "./profile-form";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";

export default async function SettingsPage() {
  const { user } = await withAuth({ ensureSignedIn: true });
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
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

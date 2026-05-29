"use client";

import { useActionState, useMemo, useState } from "react";
import { useFormStatus } from "react-dom";
import { ArrowRight, Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/components/ui/combobox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Spinner } from "@/components/ui/spinner";
import { COUNTRIES } from "@/lib/countries";
import type { Plan } from "@/lib/plans";
import {
  submitOnboardingProfile,
  selectOnboardingPlan,
  type ProfileFormState,
  type PlanFormState,
} from "./actions";

type CountryItem = { value: string; label: string };

const COUNTRY_ITEMS: CountryItem[] = COUNTRIES.map((c) => ({
  value: c.code,
  label: c.name,
}));

const PROFILE_INITIAL_STATE: ProfileFormState = { ok: false, errors: {} };
const PLAN_INITIAL_STATE: PlanFormState = { error: null };

function ProfileSubmitButton() {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" className="w-full" disabled={pending}>
      {pending ? (
        <Spinner className="mr-1.5" />
      ) : (
        <ArrowRight className="mr-1.5 size-4" />
      )}
      {pending ? "Saving…" : "Continue"}
    </Button>
  );
}

function PlanSubmitButton({
  plan,
  isSelecting,
}: {
  plan: Plan;
  isSelecting: boolean;
}) {
  const { pending } = useFormStatus();
  return (
    <Button
      type="submit"
      name="plan"
      value={plan.slug}
      className="w-full"
      variant={plan.highlighted ? "default" : "outline"}
      disabled={isSelecting}
    >
      {pending && <Spinner className="mr-1.5" />}
      {plan.price === 0 ? "Start free" : "Choose plan"}
    </Button>
  );
}

export function OnboardingFlow({
  email,
  initialFirstName,
  initialLastName,
  initialCountry,
  plans,
}: {
  email: string;
  initialFirstName: string;
  initialLastName: string;
  initialCountry: string;
  plans: Plan[];
}) {
  const [profileState, profileAction] = useActionState(
    submitOnboardingProfile,
    PROFILE_INITIAL_STATE
  );
  const [planState, planAction, planPending] = useActionState(
    selectOnboardingPlan,
    PLAN_INITIAL_STATE
  );

  const [selectedCountry, setSelectedCountry] = useState<CountryItem | null>(
    () => COUNTRY_ITEMS.find((c) => c.value === initialCountry) ?? null
  );

  const planDialogOpen = profileState.ok;

  const orderedPlans = useMemo(
    () => plans.filter((p) => p.stripePriceId || p.slug === "free"),
    [plans]
  );

  return (
    <>
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-xl">Welcome to Parashell</CardTitle>
          <p className="text-sm text-muted-foreground">
            Let&apos;s set up your account. You&apos;re signed in as{" "}
            <span className="font-medium text-foreground">{email}</span>.
          </p>
        </CardHeader>
        <form action={profileAction}>
          <CardContent className="flex flex-col gap-4 pb-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="firstName">First name</Label>
                <Input
                  id="firstName"
                  name="firstName"
                  autoComplete="given-name"
                  defaultValue={initialFirstName}
                  required
                  maxLength={255}
                  aria-invalid={!!profileState.errors.firstName}
                />
                {profileState.errors.firstName && (
                  <p className="text-xs text-destructive" aria-live="polite">
                    {profileState.errors.firstName}
                  </p>
                )}
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="lastName">Last name</Label>
                <Input
                  id="lastName"
                  name="lastName"
                  autoComplete="family-name"
                  defaultValue={initialLastName}
                  required
                  maxLength={255}
                  aria-invalid={!!profileState.errors.lastName}
                />
                {profileState.errors.lastName && (
                  <p className="text-xs text-destructive" aria-live="polite">
                    {profileState.errors.lastName}
                  </p>
                )}
              </div>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="country-input">Country</Label>
              <input
                type="hidden"
                name="country"
                value={selectedCountry?.value ?? ""}
              />
              <Combobox
                items={COUNTRY_ITEMS}
                value={selectedCountry}
                onValueChange={(value) =>
                  setSelectedCountry(value as CountryItem | null)
                }
                isItemEqualToValue={(a, b) =>
                  (a as CountryItem).value === (b as CountryItem).value
                }
              >
                <ComboboxInput
                  id="country-input"
                  placeholder="Select your country"
                  aria-invalid={!!profileState.errors.country}
                />
                <ComboboxContent>
                  <ComboboxEmpty>No country found.</ComboboxEmpty>
                  <ComboboxList>
                    {(item: CountryItem) => (
                      <ComboboxItem key={item.value} value={item}>
                        {item.label}
                      </ComboboxItem>
                    )}
                  </ComboboxList>
                </ComboboxContent>
              </Combobox>
              {profileState.errors.country && (
                <p className="text-xs text-destructive" aria-live="polite">
                  {profileState.errors.country}
                </p>
              )}
            </div>
            {profileState.errors.form && (
              <div
                className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive"
                aria-live="polite"
              >
                {profileState.errors.form}
              </div>
            )}
          </CardContent>
          <CardFooter className="pt-2">
            <ProfileSubmitButton />
          </CardFooter>
        </form>
      </Card>

      <Dialog
        open={planDialogOpen}
        onOpenChange={() => {}}
        disablePointerDismissal
      >
        <DialogContent showCloseButton={false} className="sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>Choose your plan</DialogTitle>
            <DialogDescription>
              Pick the plan that fits you best. You can change it anytime from
              billing.
            </DialogDescription>
          </DialogHeader>
          {planState.error && (
            <div
              className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive"
              aria-live="polite"
            >
              {planState.error}
            </div>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4 items-stretch">
            {orderedPlans.map((plan) => (
              <Card
                key={plan.slug}
                className={`flex h-full flex-col${
                  plan.highlighted ? " ring-2 ring-primary" : ""
                }`}
              >
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-base">{plan.name}</CardTitle>
                    {plan.highlighted && <Badge>Popular</Badge>}
                  </div>
                  <div>
                    {plan.price === 0 ? (
                      <span className="text-xl font-bold text-foreground">
                        Free
                      </span>
                    ) : (
                      <span>
                        <span className="text-xl font-bold text-foreground">
                          ${plan.price}
                        </span>
                        <span className="text-muted-foreground">/mo</span>
                      </span>
                    )}
                  </div>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col">
                  <ul className="flex flex-col gap-2">
                    {plan.features.map((feature, i) => (
                      <li
                        key={i}
                        className="flex items-start gap-2 text-xs text-muted-foreground"
                      >
                        <Check className="mt-0.5 size-3.5 shrink-0 text-primary" />
                        <span>{feature}</span>
                      </li>
                    ))}
                  </ul>
                  <div className="min-h-[5px] flex-1" />
                </CardContent>
                <CardFooter>
                  <form action={planAction} className="w-full">
                    <PlanSubmitButton plan={plan} isSelecting={planPending} />
                  </form>
                </CardFooter>
              </Card>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}

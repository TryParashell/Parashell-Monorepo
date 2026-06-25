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
import { Skeleton } from "@/components/ui/skeleton";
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
import type { Country } from "@/lib/countries";
import type { Plan } from "@/lib/plans";
import type { ResumeState } from "@/lib/onboarding";
import { HCAPTCHA_SITE_KEY } from "@/lib/hcaptcha";
import { HcaptchaField } from "./hcaptcha-field";
import { CountryFlag } from "./country-flag";
import { useGeoCountry } from "./use-geo-country";
import {
  submitOnboardingProfile,
  selectOnboardingPlan,
  type ProfileFormState,
  type PlanFormState,
} from "./actions";

type CountryItem = {
  value: string;
  label: string;
  callingCode: string;
};

type Step = "profile" | "plan";

const STEP_ORDER: Step[] = ["profile", "plan"];

const PROFILE_INITIAL_STATE: ProfileFormState = { ok: false, errors: {} };
const PLAN_INITIAL_STATE: PlanFormState = { error: null };

function StepSubmitButton({
  idleLabel,
  pendingLabel,
  icon,
  disabled,
}: {
  idleLabel: string;
  pendingLabel: string;
  icon?: React.ReactNode;
  disabled?: boolean;
}) {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" className="w-full" disabled={pending || disabled}>
      {pending ? <Spinner className="mr-1.5" /> : icon}
      {pending ? pendingLabel : idleLabel}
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

function CountryCombobox({
  items,
  value,
  onValueChange,
  id,
  placeholder,
  renderItemLabel,
  invalid,
}: {
  items: CountryItem[];
  value: CountryItem | null;
  onValueChange: (value: CountryItem | null) => void;
  id: string;
  placeholder: string;
  renderItemLabel: (item: CountryItem) => React.ReactNode;
  invalid?: boolean;
}) {
  return (
    <Combobox
      items={items}
      value={value}
      onValueChange={(next) => onValueChange(next as CountryItem | null)}
      isItemEqualToValue={(a, b) =>
        (a as CountryItem).value === (b as CountryItem).value
      }
    >
      <ComboboxInput id={id} placeholder={placeholder} aria-invalid={invalid} />
      <ComboboxContent>
        <ComboboxEmpty>No country found.</ComboboxEmpty>
        <ComboboxList>
          {(item: CountryItem) => (
            <ComboboxItem key={item.value} value={item}>
              {renderItemLabel(item)}
            </ComboboxItem>
          )}
        </ComboboxList>
      </ComboboxContent>
    </Combobox>
  );
}

export function OnboardingFlow({
  email,
  initialFirstName,
  initialLastName,
  initialCountry,
  countries,
  plans,
  resume,
}: {
  email: string;
  initialFirstName: string;
  initialLastName: string;
  initialCountry: string;
  countries: Country[];
  plans: Plan[];
  resume: ResumeState;
}) {
  const countryItems = useMemo<CountryItem[]>(
    () =>
      countries.map((c) => ({
        value: c.code,
        label: c.name,
        callingCode: c.callingCode,
      })),
    [countries],
  );

  const [profileState, profileAction] = useActionState(
    submitOnboardingProfile,
    PROFILE_INITIAL_STATE,
  );
  const [planState, planAction, planPending] = useActionState(
    selectOnboardingPlan,
    PLAN_INITIAL_STATE,
  );

  const initialCountryItem = useMemo(
    () => countryItems.find((c) => c.value === initialCountry) ?? null,
    [countryItems, initialCountry],
  );

  const [userCountry, setUserCountry] = useState<CountryItem | null>(
    initialCountryItem,
  );
  const [countryTouched, setCountryTouched] = useState(false);
  const [captchaToken, setCaptchaToken] = useState("");

  const geo = useGeoCountry(initialCountryItem === null);

  const geoCountryItem = useMemo<CountryItem | null>(() => {
    if (!geo.countryCode) {
      return null;
    }
    return countryItems.find((c) => c.value === geo.countryCode) ?? null;
  }, [geo.countryCode, countryItems]);

  const selectedCountry = countryTouched
    ? userCountry
    : (userCountry ?? geoCountryItem);

  const clientStep: Step = profileState.ok ? "plan" : "profile";

  const step: Step = useMemo(() => {
    const clientIdx = STEP_ORDER.indexOf(clientStep);
    const resumeIdx = STEP_ORDER.indexOf(resume.step);
    return STEP_ORDER[Math.max(clientIdx, resumeIdx)];
  }, [clientStep, resume.step]);

  const orderedPlans = useMemo(
    () => plans.filter((p) => p.stripePriceId || p.slug === "free"),
    [plans],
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

        {step === "profile" && (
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
                <div className="flex items-center gap-2">
                  <Label htmlFor="country-input">Country</Label>
                  {geo.loading && (
                    <Spinner className="size-3.5 text-muted-foreground" />
                  )}
                </div>
                <input
                  type="hidden"
                  name="country"
                  value={selectedCountry?.value ?? ""}
                />
                {geo.loading ? (
                  <Skeleton className="h-8 w-full" />
                ) : (
                  <CountryCombobox
                    items={countryItems}
                    value={selectedCountry}
                    onValueChange={(next) => {
                      setCountryTouched(true);
                      setUserCountry(next);
                    }}
                    id="country-input"
                    placeholder="Select your country"
                    invalid={!!profileState.errors.country}
                    renderItemLabel={(item) => (
                      <span className="flex items-center gap-2">
                        <CountryFlag code={item.value} title={item.label} />
                        <span>{item.label}</span>
                      </span>
                    )}
                  />
                )}
                {profileState.errors.country && (
                  <p className="text-xs text-destructive" aria-live="polite">
                    {profileState.errors.country}
                  </p>
                )}
              </div>
              <input type="hidden" name="hcaptchaToken" value={captchaToken} />
              <HcaptchaField
                siteKey={HCAPTCHA_SITE_KEY}
                onVerify={setCaptchaToken}
                invalid={!!profileState.errors.captcha}
              />
              {profileState.errors.captcha && (
                <p className="text-xs text-destructive" aria-live="polite">
                  {profileState.errors.captcha}
                </p>
              )}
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
              <StepSubmitButton
                idleLabel="Continue"
                pendingLabel="Saving…"
                icon={<ArrowRight className="mr-1.5 size-4" />}
                disabled={!captchaToken}
              />
            </CardFooter>
          </form>
        )}
      </Card>

      <Dialog
        open={step === "plan"}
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

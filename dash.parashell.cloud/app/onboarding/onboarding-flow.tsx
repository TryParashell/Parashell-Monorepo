"use client";

import { useActionState, useEffect, useMemo, useState } from "react";
import { useFormStatus } from "react-dom";
import { ArrowRight, Check, Phone, LifeBuoy } from "lucide-react";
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
import {
  InputOTP,
  InputOTPGroup,
  InputOTPSlot,
} from "@/components/ui/input-otp";
import { Spinner } from "@/components/ui/spinner";
import type { Country } from "@/lib/countries";
import type { Plan } from "@/lib/plans";
import type { ResumeState } from "@/lib/onboarding";
import { HCAPTCHA_SITE_KEY } from "@/lib/hcaptcha";
import { HcaptchaField } from "./hcaptcha-field";
import {
  submitOnboardingProfile,
  sendPhoneCode,
  verifyPhoneCode,
  selectOnboardingPlan,
  type ProfileFormState,
  type PhoneSendState,
  type VerifyFormState,
  type PlanFormState,
} from "./actions";

type CountryItem = {
  value: string;
  label: string;
  callingCode: string;
  flag: string;
};

type Step = "profile" | "phone" | "verify" | "locked" | "plan";

const STEP_ORDER: Step[] = ["profile", "phone", "verify", "locked", "plan"];

const PROFILE_INITIAL_STATE: ProfileFormState = { ok: false, errors: {} };
const PHONE_INITIAL_STATE: PhoneSendState = {
  status: "idle",
  maskedNumber: null,
  sendsRemaining: 3,
  cooldownUntil: null,
  supportReference: null,
  error: null,
};
const VERIFY_INITIAL_STATE: VerifyFormState = {
  status: "code",
  sendsRemaining: 3,
  supportReference: null,
  error: null,
};
const PLAN_INITIAL_STATE: PlanFormState = { error: null };

function useCountdown(target: number | null): number {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    if (!target) {
      return;
    }
    const interval = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(interval);
  }, [target]);

  if (!target) {
    return 0;
  }
  return Math.max(Math.ceil((target - now) / 1000), 0);
}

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

function ResendButton({
  cooldownUntil,
  sendsRemaining,
}: {
  cooldownUntil: number | null;
  sendsRemaining: number;
}) {
  const { pending } = useFormStatus();
  const remaining = useCountdown(cooldownUntil);
  const blocked = remaining > 0 || sendsRemaining <= 0;

  let label = "Resend code";
  if (pending) {
    label = "Sending…";
  } else if (remaining > 0) {
    label = `Resend code in ${remaining}s`;
  } else if (sendsRemaining > 0) {
    label = `Resend code (${sendsRemaining} left)`;
  }

  return (
    <Button
      type="submit"
      variant="outline"
      className="w-full"
      disabled={pending || blocked}
    >
      {pending && <Spinner className="mr-1.5" />}
      {label}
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
        flag: c.flag,
      })),
    [countries]
  );

  const [profileState, profileAction] = useActionState(
    submitOnboardingProfile,
    PROFILE_INITIAL_STATE
  );
  const [phoneState, phoneAction] = useActionState(
    sendPhoneCode,
    PHONE_INITIAL_STATE
  );
  const [verifyState, verifyAction] = useActionState(
    verifyPhoneCode,
    VERIFY_INITIAL_STATE
  );
  const [planState, planAction, planPending] = useActionState(
    selectOnboardingPlan,
    PLAN_INITIAL_STATE
  );

  const initialCountryItem = useMemo(
    () => countryItems.find((c) => c.value === initialCountry) ?? null,
    [countryItems, initialCountry]
  );

  const [selectedCountry, setSelectedCountry] = useState<CountryItem | null>(
    initialCountryItem
  );
  const [dialCountry, setDialCountry] = useState<CountryItem | null>(
    initialCountryItem
  );
  const [code, setCode] = useState("");
  const [captchaToken, setCaptchaToken] = useState("");

  const clientStep: Step = useMemo(() => {
    if (verifyState.status === "verified") return "plan";
    if (phoneState.status === "locked" || verifyState.status === "locked") {
      return "locked";
    }
    if (phoneState.status === "sent") return "verify";
    if (profileState.ok) return "phone";
    return "profile";
  }, [profileState.ok, phoneState.status, verifyState.status]);

  const step: Step = useMemo(() => {
    const clientIdx = STEP_ORDER.indexOf(clientStep);
    const resumeIdx = STEP_ORDER.indexOf(resume.step);
    const lockedReached =
      clientStep === "locked" || resume.step === "locked";
    if (lockedReached && clientStep !== "plan" && resume.step !== "plan") {
      return "locked";
    }
    return STEP_ORDER[Math.max(clientIdx, resumeIdx)];
  }, [clientStep, resume.step]);

  const maskedNumber =
    phoneState.maskedNumber ??
    (resume.step === "verify" ? resume.maskedNumber : null);

  const cooldownUntil =
    phoneState.cooldownUntil ??
    (resume.step === "verify" ? resume.cooldownUntil : null);

  const supportReference =
    verifyState.supportReference ??
    phoneState.supportReference ??
    (resume.step === "locked" ? resume.supportReference : null);

  const sendsRemaining =
    phoneState.status === "idle" && resume.step === "verify"
      ? resume.sendsRemaining
      : phoneState.sendsRemaining;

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
                <Label htmlFor="country-input">Country</Label>
                <input
                  type="hidden"
                  name="country"
                  value={selectedCountry?.value ?? ""}
                />
                <CountryCombobox
                  items={countryItems}
                  value={selectedCountry}
                  onValueChange={setSelectedCountry}
                  id="country-input"
                  placeholder="Select your country"
                  invalid={!!profileState.errors.country}
                  renderItemLabel={(item) => (
                    <span className="flex items-center gap-2">
                      <span aria-hidden="true">{item.flag}</span>
                      <span>{item.label}</span>
                    </span>
                  )}
                />
                {profileState.errors.country && (
                  <p className="text-xs text-destructive" aria-live="polite">
                    {profileState.errors.country}
                  </p>
                )}
              </div>
              <input
                type="hidden"
                name="hcaptchaToken"
                value={captchaToken}
              />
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

        {step === "phone" && (
          <form action={phoneAction}>
            <CardContent className="flex flex-col gap-4 pb-4">
              <p className="text-sm text-muted-foreground">
                Verify your phone number. We&apos;ll text you a 6-digit code.
              </p>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="dial-country">Country code</Label>
                <input
                  type="hidden"
                  name="region"
                  value={dialCountry?.value ?? ""}
                />
                <CountryCombobox
                  items={countryItems}
                  value={dialCountry}
                  onValueChange={setDialCountry}
                  id="dial-country"
                  placeholder="Select country code"
                  invalid={!!phoneState.error}
                  renderItemLabel={(item) => (
                    <span className="flex items-center gap-2">
                      <span aria-hidden="true">{item.flag}</span>
                      <span>{item.label}</span>
                      <span className="ml-auto text-muted-foreground">
                        +{item.callingCode}
                      </span>
                    </span>
                  )}
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="phone">Phone number</Label>
                <div className="flex items-center gap-2">
                  <span className="flex h-8 min-w-12 items-center justify-center rounded-lg border border-input px-2.5 text-sm text-muted-foreground">
                    {dialCountry ? `+${dialCountry.callingCode}` : "+—"}
                  </span>
                  <Input
                    id="phone"
                    name="phone"
                    type="tel"
                    inputMode="tel"
                    autoComplete="tel-national"
                    placeholder="Your phone number"
                    required
                    maxLength={40}
                    aria-invalid={!!phoneState.error}
                  />
                </div>
              </div>
              {phoneState.error && (
                <div
                  className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive"
                  aria-live="polite"
                >
                  {phoneState.error}
                </div>
              )}
            </CardContent>
            <CardFooter className="pt-2">
              <StepSubmitButton
                idleLabel="Send code"
                pendingLabel="Sending…"
                icon={<Phone className="mr-1.5 size-4" />}
              />
            </CardFooter>
          </form>
        )}

        {step === "verify" && (
          <>
            <form action={verifyAction}>
              <CardContent className="flex flex-col items-center gap-4 pb-2">
                <p className="text-center text-sm text-muted-foreground">
                  Enter the 6-digit code we sent to{" "}
                  <span className="font-medium text-foreground">
                    {maskedNumber}
                  </span>
                  .
                </p>
                <input type="hidden" name="code" value={code} />
                <InputOTP
                  maxLength={6}
                  value={code}
                  onChange={setCode}
                  name="code-display"
                  containerClassName="justify-center"
                >
                  <InputOTPGroup aria-invalid={!!verifyState.error}>
                    <InputOTPSlot index={0} />
                    <InputOTPSlot index={1} />
                    <InputOTPSlot index={2} />
                    <InputOTPSlot index={3} />
                    <InputOTPSlot index={4} />
                    <InputOTPSlot index={5} />
                  </InputOTPGroup>
                </InputOTP>
                {verifyState.error && (
                  <div
                    className="w-full rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-center text-sm text-destructive"
                    aria-live="polite"
                  >
                    {verifyState.error}
                  </div>
                )}
              </CardContent>
              <CardFooter className="pt-2">
                <StepSubmitButton
                  idleLabel="Verify"
                  pendingLabel="Verifying…"
                  icon={<Check className="mr-1.5 size-4" />}
                />
              </CardFooter>
            </form>
            <CardContent className="pt-0 pb-4">
              <form action={phoneAction}>
                <ResendButton
                  cooldownUntil={cooldownUntil}
                  sendsRemaining={sendsRemaining}
                />
              </form>
              <p className="mt-2 text-center text-xs text-muted-foreground">
                {sendsRemaining > 0
                  ? `${sendsRemaining} of 3 codes remaining.`
                  : "No codes remaining."}
              </p>
            </CardContent>
          </>
        )}

        {step === "locked" && (
          <CardContent className="flex flex-col items-center gap-4 pb-6">
            <div className="flex size-12 items-center justify-center rounded-full bg-destructive/10">
              <LifeBuoy className="size-6 text-destructive" />
            </div>
            <div className="space-y-1 text-center">
              <p className="text-base font-medium text-foreground">
                Phone verification failed
              </p>
              <p className="text-sm text-muted-foreground">
                You&apos;ve used all 3 verification codes. For your security we
                can&apos;t finish setting up the account automatically.
              </p>
            </div>
            <div className="w-full rounded-lg border border-border bg-muted/50 p-4 text-center">
              <p className="text-xs text-muted-foreground">
                Support ticket reference
              </p>
              <p className="font-mono text-sm font-medium text-foreground">
                {supportReference}
              </p>
            </div>
            <p className="text-center text-xs text-muted-foreground">
              We&apos;ve logged a ticket. Contact{" "}
              <a
                href={`mailto:support@parashell.app?subject=Phone%20verification%20${supportReference ?? ""}`}
                className="underline underline-offset-2 hover:text-foreground"
              >
                support@parashell.app
              </a>{" "}
              with this reference to continue.
            </p>
          </CardContent>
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

"use client";

import { Suspense, useActionState, useMemo } from "react";
import { useFormStatus } from "react-dom";
import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import type { Country } from "@/lib/countries";
import {
  CountryField,
  CountryFieldSkeleton,
  type CountryItem,
} from "@/app/onboarding/country-field";
import { updateProfile, type ProfileSettingsState } from "./actions";

const INITIAL_STATE: ProfileSettingsState = { status: "idle", errors: {} };

function SaveButton() {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" disabled={pending}>
      {pending && <Spinner className="mr-1.5" />}
      {pending ? "Saving…" : "Save changes"}
    </Button>
  );
}

export function ProfileForm({
  firstName,
  lastName,
  country,
  countries,
}: {
  firstName: string;
  lastName: string;
  country: string;
  countries: Country[];
}) {
  const [state, action] = useActionState(updateProfile, INITIAL_STATE);

  const countryItems = useMemo<CountryItem[]>(
    () =>
      countries.map((c) => ({
        value: c.code,
        label: c.name,
        callingCode: c.callingCode,
      })),
    [countries],
  );

  const initialCountryItem = useMemo(
    () =>
      countryItems.find((c) => c.value === country.toUpperCase()) ?? null,
    [countryItems, country],
  );

  return (
    <form action={action} className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="firstName">First name</Label>
          <Input
            id="firstName"
            name="firstName"
            autoComplete="given-name"
            defaultValue={firstName}
            required
            maxLength={255}
            aria-invalid={!!state.errors.firstName}
          />
          {state.errors.firstName && (
            <p className="text-xs text-destructive" aria-live="polite">
              {state.errors.firstName}
            </p>
          )}
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="lastName">Last name</Label>
          <Input
            id="lastName"
            name="lastName"
            autoComplete="family-name"
            defaultValue={lastName}
            required
            maxLength={255}
            aria-invalid={!!state.errors.lastName}
          />
          {state.errors.lastName && (
            <p className="text-xs text-destructive" aria-live="polite">
              {state.errors.lastName}
            </p>
          )}
        </div>
      </div>
      <Suspense fallback={<CountryFieldSkeleton />}>
        <CountryField
          items={countryItems}
          initialCountry={initialCountryItem}
          geoEnabled={initialCountryItem === null}
          invalid={!!state.errors.country}
          error={state.errors.country}
        />
      </Suspense>
      {state.errors.form && (
        <div
          className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive"
          aria-live="polite"
        >
          {state.errors.form}
        </div>
      )}
      {state.status === "success" && (
        <div
          className="flex items-center gap-2 rounded-lg border border-border bg-muted/50 p-3 text-sm text-foreground"
          aria-live="polite"
        >
          <Check className="size-4 text-primary" />
          Profile updated.
        </div>
      )}
      <div>
        <SaveButton />
      </div>
    </form>
  );
}

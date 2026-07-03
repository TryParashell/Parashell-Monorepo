"use client";

import { use, useState } from "react";
import { cn } from "@/lib/utils";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";
import { Spinner } from "@/components/ui/spinner";
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/components/ui/combobox";
import { CountryFlag } from "./country-flag";
import { getGeoCountryPromise } from "./use-geo-country";

export type CountryItem = {
  value: string;
  label: string;
  callingCode: string;
};

const RESOLVED_NULL: Promise<string | null> = Promise.resolve(null);

export function CountryFieldSkeleton() {
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center gap-2">
        <Label htmlFor="country-input">Country</Label>
        <Spinner className="size-3.5 text-muted-foreground" />
      </div>
      <Skeleton className="h-8 w-full" />
    </div>
  );
}

export function CountryField({
  items,
  initialCountry,
  geoEnabled,
  invalid,
  error,
}: {
  items: CountryItem[];
  initialCountry: CountryItem | null;
  geoEnabled: boolean;
  invalid?: boolean;
  error?: string;
}) {
  const geoCode = use(geoEnabled ? getGeoCountryPromise() : RESOLVED_NULL);
  const geoItem = geoCode
    ? (items.find((c) => c.value === geoCode) ?? null)
    : null;

  const [userCountry, setUserCountry] = useState<CountryItem | null>(
    initialCountry,
  );
  const [touched, setTouched] = useState(false);

  const selected = touched ? userCountry : (userCountry ?? geoItem);

  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="country-input">Country</Label>
      <input type="hidden" name="country" value={selected?.value ?? ""} />
      <Combobox
        items={items}
        value={selected}
        onValueChange={(next) => {
          setTouched(true);
          setUserCountry(next as CountryItem | null);
        }}
        isItemEqualToValue={(a, b) =>
          (a as CountryItem).value === (b as CountryItem).value
        }
      >
        <div className="flex items-center">
          <div
            aria-hidden="true"
            draggable={false}
            className={cn(
              "pointer-events-none flex h-8 shrink-0 select-none items-center justify-center overflow-hidden rounded-lg border border-input bg-transparent transition-all duration-200 ease-out dark:bg-input/30",
              selected
                ? "mr-2 w-8 opacity-100"
                : "mr-0 w-0 border-transparent opacity-0",
            )}
          >
            {selected && (
              <CountryFlag code={selected.value} title={selected.label} />
            )}
          </div>
          <ComboboxInput
            className="flex-1"
            id="country-input"
            placeholder="Select your country"
            aria-invalid={invalid}
          />
        </div>
        <ComboboxContent>
          <ComboboxEmpty>No country found.</ComboboxEmpty>
          <ComboboxList>
            {(item: CountryItem) => (
              <ComboboxItem key={item.value} value={item}>
                <span className="flex items-center gap-2">
                  <CountryFlag code={item.value} title={item.label} />
                  <span>{item.label}</span>
                </span>
              </ComboboxItem>
            )}
          </ComboboxList>
        </ComboboxContent>
      </Combobox>
      {error && (
        <p className="text-xs text-destructive" aria-live="polite">
          {error}
        </p>
      )}
    </div>
  );
}

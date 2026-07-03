import {
  getCountries,
  getCountryCallingCode,
  isSupportedCountry,
  type CountryCode,
} from "libphonenumber-js";

export type Country = {
  code: string;
  name: string;
  callingCode: string;
};

function regionDisplayNames(): Intl.DisplayNames {
  return new Intl.DisplayNames(["en"], { type: "region" });
}

let cachedCountries: Country[] | null = null;

export function listCountries(): Country[] {
  if (cachedCountries !== null) {
    return cachedCountries;
  }

  const display = regionDisplayNames();

  const countries = getCountries()
    .map((code): Country | null => {
      const name = display.of(code);
      if (!name || name === code) {
        return null;
      }
      return {
        code,
        name,
        callingCode: getCountryCallingCode(code),
      };
    })
    .filter((entry): entry is Country => entry !== null)
    .sort((a, b) => a.name.localeCompare(b.name));

  cachedCountries = countries;
  return countries;
}

export function isValidCountryCode(code: string): boolean {
  if (!code || typeof code !== "string") {
    return false;
  }
  return isSupportedCountry(code.toUpperCase() as CountryCode);
}

export function getCountryByCode(code: string): Country | undefined {
  if (!code || typeof code !== "string") {
    return undefined;
  }
  const upper = code.toUpperCase();
  return listCountries().find((country) => country.code === upper);
}

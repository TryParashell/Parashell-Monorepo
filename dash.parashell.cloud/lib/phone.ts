import { createHash } from "node:crypto";
import {
  parsePhoneNumberFromString,
  type CountryCode,
  type PhoneNumber,
} from "libphonenumber-js";

export type ParsedPhone = {
  e164: string;
  countryCallingCode: string;
  nationalNumber: string;
  country: string | null;
  hash: string;
};

function buildHashSource(phone: PhoneNumber): string {
  const international = phone.formatInternational();
  const groups = international.split(" ").filter((group) => group.length > 0);
  const nationalGroups = groups.slice(1);
  const first = nationalGroups[0] ?? phone.nationalNumber.slice(0, 1);
  const rest = nationalGroups.slice(1).join("");
  return `${phone.countryCallingCode}_${first}_${rest}`;
}

export function hashPhoneNumber(phone: PhoneNumber): string {
  const source = buildHashSource(phone);
  return createHash("md5").update(source).digest("hex");
}

export function parsePhone(
  rawInput: string,
  regionCode: string
): ParsedPhone | null {
  if (typeof rawInput !== "string" || rawInput.trim().length === 0) {
    return null;
  }
  if (!regionCode || typeof regionCode !== "string") {
    return null;
  }

  const phone = parsePhoneNumberFromString(
    rawInput,
    regionCode.toUpperCase() as CountryCode
  );

  if (!phone || !phone.isValid()) {
    return null;
  }

  return {
    e164: phone.number,
    countryCallingCode: phone.countryCallingCode,
    nationalNumber: phone.nationalNumber,
    country: phone.country ?? null,
    hash: hashPhoneNumber(phone),
  };
}

export function maskE164(e164: string): string {
  if (e164.length <= 4) {
    return e164;
  }
  const visible = e164.slice(-2);
  const prefix = e164.slice(0, 3);
  return `${prefix}${"\u2022".repeat(Math.max(e164.length - 5, 3))}${visible}`;
}

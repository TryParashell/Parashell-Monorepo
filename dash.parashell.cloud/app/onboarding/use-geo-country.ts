"use client";

import { useEffect, useState } from "react";

const GEO_ENDPOINT = "https://ipapi.co/json/";
const GEO_TIMEOUT_MS = 3000;

type GeoCountryState = {
  loading: boolean;
  countryCode: string | null;
};

export function useGeoCountry(enabled: boolean): GeoCountryState {
  const [state, setState] = useState<GeoCountryState>({
    loading: enabled,
    countryCode: null,
  });

  useEffect(() => {
    if (!enabled) {
      setState({ loading: false, countryCode: null });
      return;
    }

    let active = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), GEO_TIMEOUT_MS);

    fetch(GEO_ENDPOINT, {
      signal: controller.signal,
      headers: { Accept: "application/json" },
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((data: { country_code?: unknown } | null) => {
        if (!active) {
          return;
        }
        const raw = data?.country_code;
        const code =
          typeof raw === "string" && /^[A-Za-z]{2}$/.test(raw)
            ? raw.toUpperCase()
            : null;
        setState({ loading: false, countryCode: code });
      })
      .catch(() => {
        if (!active) {
          return;
        }
        setState({ loading: false, countryCode: null });
      })
      .finally(() => clearTimeout(timeout));

    return () => {
      active = false;
      clearTimeout(timeout);
      controller.abort();
    };
  }, [enabled]);

  return state;
}

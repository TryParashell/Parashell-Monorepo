"use client";

const GEO_ENDPOINT = "https://ipapi.co/json/";
const GEO_TIMEOUT_MS = 3000;

let geoPromise: Promise<string | null> | null = null;

function fetchGeoCountry(): Promise<string | null> {
  return new Promise((resolve) => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      controller.abort();
      resolve(null);
    }, GEO_TIMEOUT_MS);

    fetch(GEO_ENDPOINT, {
      signal: controller.signal,
      headers: { Accept: "application/json" },
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((data: { country_code?: unknown } | null) => {
        clearTimeout(timer);
        const raw = data?.country_code;
        resolve(
          typeof raw === "string" && /^[A-Za-z]{2}$/.test(raw)
            ? raw.toUpperCase()
            : null,
        );
      })
      .catch(() => {
        clearTimeout(timer);
        resolve(null);
      });
  });
}

export function getGeoCountryPromise(): Promise<string | null> {
  if (typeof window === "undefined") {
    return Promise.resolve(null);
  }
  if (geoPromise === null) {
    geoPromise = fetchGeoCountry();
  }
  return geoPromise;
}

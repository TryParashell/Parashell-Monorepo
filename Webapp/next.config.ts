import type { NextConfig } from "next";
import DopplerSDK from "@dopplerhq/node-sdk";

async function loadDopplerSecrets(): Promise<Record<string, string>> {
  const token = process.env.DOPPLER_TOKEN;
  const project = process.env.DOPPLER_PROJECT;
  const config = process.env.DOPPLER_CONFIG;

  if (!token || !project || !config) {
    return {};
  }

  const client = new DopplerSDK({ accessToken: token });

  try {
    const response = await client.secrets.list(project, config);
    const secrets: Record<string, string> = {};

    if (response?.secrets) {
      for (const [key, value] of Object.entries(response.secrets)) {
        if (
          value &&
          typeof value === "object" &&
          "computed" in value &&
          typeof value.computed === "string"
        ) {
          secrets[key] = value.computed;
        }
      }
    }

    return secrets;
  } catch (err) {
    console.error(
      "[next.config] Failed to fetch Doppler secrets:",
      err instanceof Error ? err.message : err
    );
    return {};
  }
}

const securityHeaders = [
  {
    key: "X-DNS-Prefetch-Control",
    value: "on",
  },
  {
    key: "Strict-Transport-Security",
    value: "max-age=63072000; includeSubDomains; preload",
  },
  {
    key: "X-Frame-Options",
    value: "DENY",
  },
  {
    key: "X-Content-Type-Options",
    value: "nosniff",
  },
  {
    key: "Referrer-Policy",
    value: "strict-origin-when-cross-origin",
  },
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=(), browsing-topics=()",
  },
  {
    key: "X-XSS-Protection",
    value: "1; mode=block",
  },
  {
    key: "Content-Security-Policy",
    value: [
      "default-src 'self'",
      "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
      "style-src 'self' 'unsafe-inline'",
      "img-src 'self' data: blob: https:",
      "font-src 'self' https://fonts.gstatic.com",
      "connect-src 'self' https://api.stripe.com",
      "frame-src 'self' https://js.stripe.com https://hooks.stripe.com",
      "object-src 'none'",
      "base-uri 'self'",
      "form-action 'self'",
      "frame-ancestors 'none'",
      "upgrade-insecure-requests",
    ].join("; "),
  },
];

export default async function getNextConfig(): Promise<NextConfig> {
  const secrets = await loadDopplerSecrets();

  for (const [key, value] of Object.entries(secrets)) {
    if (!process.env[key]) {
      process.env[key] = value;
    }
  }

  if (secrets["APP_URL"] && !process.env["NEXT_PUBLIC_WORKOS_REDIRECT_URI"]) {
    process.env["NEXT_PUBLIC_WORKOS_REDIRECT_URI"] =
      `${secrets["APP_URL"].replace(/\/+$/, "")}/callback`;
  }

  return {
    headers: async () => [
      {
        source: "/(.*)",
        headers: securityHeaders,
      },
    ],
    poweredByHeader: false,
    env: {
      WORKOS_CLIENT_ID: process.env.WORKOS_CLIENT_ID ?? "",
      WORKOS_API_KEY: process.env.WORKOS_API_KEY ?? "",
      WORKOS_COOKIE_PASSWORD: process.env.WORKOS_COOKIE_PASSWORD ?? "",
      NEXT_PUBLIC_WORKOS_REDIRECT_URI: process.env.NEXT_PUBLIC_WORKOS_REDIRECT_URI ?? "",
      STRIPE_SECRET_KEY: process.env.STRIPE_SECRET_KEY ?? "",
      STRIPE_WEBHOOK_SECRET: process.env.STRIPE_WEBHOOK_SECRET ?? "",
      STRIPE_FREE_PRICE_ID: process.env.STRIPE_FREE_PRICE_ID ?? "",
      STRIPE_PRO_PRICE_ID: process.env.STRIPE_PRO_PRICE_ID ?? "",
      STRIPE_POWER_PRICE_ID: process.env.STRIPE_POWER_PRICE_ID ?? "",
      STRIPE_ULTRA_PRICE_ID: process.env.STRIPE_ULTRA_PRICE_ID ?? "",
      STRIPE_OVERAGE_PRICE_ID: process.env.STRIPE_OVERAGE_PRICE_ID ?? "",
      DATABASE_URL: process.env.DATABASE_URL ?? "",
      APP_URL: process.env.APP_URL ?? "",
    },
  };
}

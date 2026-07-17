import type { NextConfig } from "next";
import { resolveRedirectUri } from "./lib/redirect-uri";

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
];

export default async function getNextConfig(): Promise<NextConfig> {
  const resolvedRedirectUri = resolveRedirectUri(
    process.env["NEXT_PUBLIC_WORKOS_REDIRECT_URI"],
    process.env.APP_URL,
  );
  if (resolvedRedirectUri) {
    process.env["NEXT_PUBLIC_WORKOS_REDIRECT_URI"] = resolvedRedirectUri;
  }

  return {
    headers: async () => [
      {
        source: "/(.*)",
        headers: securityHeaders,
      },
    ],
    poweredByHeader: false,
  };
}

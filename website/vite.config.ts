import { defineConfig, PluginOption } from "vite";
import { solidStart } from "@solidjs/start/config";
import { nitro } from "nitro/vite";

function posthogRouteRules() {
  const host = process.env.VITE_POSTHOG_HOST;
  if (!host) return undefined;

  let prefix: string;
  try {
    const parsed = new URL(host);
    if (/(^|\.)posthog\.com$/i.test(parsed.hostname)) return undefined;
    prefix = parsed.pathname.replace(/\/+$/, "");
  } catch {
    return undefined;
  }
  if (!prefix || prefix === "/") return undefined;

  const region = (process.env.VITE_POSTHOG_REGION ?? "us").toLowerCase();
  const ingestion = `https://${region}.i.posthog.com`;
  const assets = `https://${region}-assets.i.posthog.com`;

  return {
    [`${prefix}/static/**`]: { proxy: `${assets}/static/**` },
    [`${prefix}/**`]: { proxy: `${ingestion}/**` },
  };
}

export default defineConfig({
  plugins: [
    solidStart({
      middleware: "./src/middleware.ts",
    }) as PluginOption,
    nitro({
      compatibilityDate: "2024-09-19",
      preset: "vercel",
      routeRules: posthogRouteRules(),
    }),
  ],
  server: {
    allowedHosts: true,
    port: 3001,
  },
  build: {
    minify: false,
  },
});

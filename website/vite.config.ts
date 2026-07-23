import { defineConfig, PluginOption } from "vite";
import { solidStart } from "@solidjs/start/config";
import { nitro } from "nitro/vite";

export default defineConfig({
  plugins: [
    solidStart({
      middleware: "./src/middleware.ts",
    }) as PluginOption,
    nitro({
      compatibilityDate: "2024-09-19",
      preset: "vercel",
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

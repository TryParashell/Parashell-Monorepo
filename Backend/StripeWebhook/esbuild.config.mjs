import { build } from "esbuild";

await build({
  entryPoints: ["src/handler.ts"],
  bundle: true,
  platform: "node",
  target: "node20",
  format: "cjs",
  outfile: "dist/handler.js",
  sourcemap: true,
  minify: true,
  legalComments: "none",
  external: ["@aws-sdk/*"],
  logLevel: "info",
});

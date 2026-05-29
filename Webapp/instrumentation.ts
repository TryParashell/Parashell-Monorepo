export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    const missing = [
      "STRIPE_SECRET_KEY",
      "STRIPE_WEBHOOK_SECRET",
      "DATABASE_URL",
      "APP_URL",
    ].filter((key) => !process.env[key] || process.env[key] === "");

    if (missing.length > 0) {
      console.warn(
        `[startup] The following environment variables are missing: ${missing.join(", ")}. Run the app with "doppler run -- pnpm dev" to inject secrets.`
      );
    }
  }
}

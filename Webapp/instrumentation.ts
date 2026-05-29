export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    const { isDopplerConfigured } = await import("@/lib/doppler");

    if (!isDopplerConfigured()) {
      const missing = [
        "STRIPE_SECRET_KEY",
        "STRIPE_WEBHOOK_SECRET",
        "DATABASE_URL",
        "APP_URL",
      ].filter((key) => !process.env[key] || process.env[key] === "");

      if (missing.length > 0) {
        console.warn(
          `[startup] Doppler is not configured and the following environment variables are missing: ${missing.join(", ")}`
        );
      }
    }
  }
}

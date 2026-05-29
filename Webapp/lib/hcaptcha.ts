const HCAPTCHA_VERIFY_URL = "https://api.hcaptcha.com/siteverify";

export const HCAPTCHA_SITE_KEY = "d116b9fc-839c-4864-a4dc-cf1696765422";

type HcaptchaVerifyResponse = {
  success: boolean;
  "error-codes"?: string[];
};

export async function verifyHcaptchaToken(token: string): Promise<boolean> {
  if (!token || typeof token !== "string") {
    return false;
  }

  const secret = process.env.HCAPTCHA_SECRET;
  if (!secret) {
    throw new Error("HCAPTCHA_SECRET must be set in the environment");
  }

  const body = new URLSearchParams();
  body.set("secret", secret);
  body.set("response", token);

  let response: Response;
  try {
    response = await fetch(HCAPTCHA_VERIFY_URL, {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body,
      cache: "no-store",
    });
  } catch (err) {
    console.error(
      "[hcaptcha] Verification request failed:",
      err instanceof Error ? err.message : err
    );
    return false;
  }

  if (!response.ok) {
    console.error(`[hcaptcha] Verification returned status ${response.status}`);
    return false;
  }

  const data = (await response.json()) as HcaptchaVerifyResponse;
  if (!data.success) {
    console.warn(
      `[hcaptcha] Verification rejected: ${(data["error-codes"] ?? []).join(", ")}`
    );
  }
  return data.success === true;
}

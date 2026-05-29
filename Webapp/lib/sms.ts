import twilio from "twilio";
import type { Twilio } from "twilio";

let client: Twilio | null = null;

function getClient(): Twilio {
  if (client !== null) {
    return client;
  }

  const accountSid = process.env.TWILIO_ACCOUNT_SID;
  const authToken = process.env.TWILIO_AUTH_TOKEN;

  if (!accountSid || !authToken) {
    throw new Error(
      "TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN must be set in the environment"
    );
  }

  client = twilio(accountSid, authToken);
  return client;
}

export function buildVerificationMessage(code: string): string {
  return `Hey — here's your code for Parashell: ${code} \n If you did not request a signup code ignore this text.`;
}

export async function sendVerificationSms(
  toE164: string,
  code: string
): Promise<void> {
  const fromNumber = process.env.TWILIO_FROM_NUMBER;
  if (!fromNumber) {
    throw new Error("TWILIO_FROM_NUMBER must be set in the environment");
  }

  await getClient().messages.create({
    to: toE164,
    from: fromNumber,
    body: buildVerificationMessage(code),
  });
}

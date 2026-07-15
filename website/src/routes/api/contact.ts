import type { APIEvent } from "@solidjs/start/server";
import { i18n } from "~/i18n";
import { localeFromRequest } from "~/lib/language";
import { config } from "~/config";

interface ContactFormData {
  name: string;
  role?: string;
  company?: string;
  email: string;
  phone?: string;
  alias?: string;
  message: string;
}

function escapeHtml(value: string) {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function sendEmail(input: {
  subject: string;
  html: string;
  replyTo: string;
}): Promise<boolean> {
  const apiKey = process.env.RESEND_API_KEY;
  if (!apiKey) return false;

  const from =
    process.env.CONTACT_FROM_EMAIL ?? `Parashell <${config.contactEmail}>`;
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      from,
      to: [config.contactEmail],
      reply_to: input.replyTo,
      subject: input.subject,
      html: input.html,
    }),
  }).catch((err) => {
    console.error("Failed to send contact email:", err);
    return undefined;
  });

  if (!res) return false;
  if (!res.ok) {
    console.error(
      "Failed to send contact email:",
      res.status,
      await res.text(),
    );
    return false;
  }
  return true;
}

export async function POST(event: APIEvent) {
  const dict = i18n(localeFromRequest(event.request));
  try {
    const body = (await event.request.json()) as ContactFormData;
    const trap = typeof body.alias === "string" ? body.alias.trim() : "";

    if (trap) {
      return Response.json(
        { success: true, message: dict["enterprise.form.success.submitted"] },
        { status: 200 },
      );
    }

    if (!body.name || !body.email || !body.message) {
      return Response.json(
        { error: dict["enterprise.form.error.allFieldsRequired"] },
        { status: 400 },
      );
    }

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(body.email)) {
      return Response.json(
        { error: dict["enterprise.form.error.invalidEmailFormat"] },
        { status: 400 },
      );
    }

    const lines = [
      escapeHtml(body.message),
      "",
      "--",
      escapeHtml(body.name),
      body.role ? escapeHtml(body.role) : "",
      body.company ? escapeHtml(body.company) : "",
      escapeHtml(body.email),
      body.phone ? escapeHtml(body.phone) : "",
    ].filter((line) => line.length > 0);

    const sent = await sendEmail({
      subject: `Parashell contact from ${body.name}`,
      html: lines.join("<br>"),
      replyTo: body.email,
    });

    if (!sent) {
      if (import.meta.env.DEV) {
        console.warn(
          "Contact inquiry accepted in dev mode without email delivery",
          { email: body.email },
        );
        return Response.json(
          { success: true, message: dict["enterprise.form.success.submitted"] },
          { status: 200 },
        );
      }
      console.error("Contact inquiry delivery failed", { email: body.email });
      return Response.json(
        { error: dict["enterprise.form.error.internalServer"] },
        { status: 500 },
      );
    }

    return Response.json(
      { success: true, message: dict["enterprise.form.success.submitted"] },
      { status: 200 },
    );
  } catch (error) {
    console.error("Error processing contact form:", error);
    return Response.json(
      { error: dict["enterprise.form.error.internalServer"] },
      { status: 500 },
    );
  }
}

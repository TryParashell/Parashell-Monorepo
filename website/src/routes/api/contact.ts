import type { APIEvent } from "@solidjs/start/server";
import { config } from "~/config";

export async function POST(event: APIEvent) {
  const body = await event.request.text();

  try {
    const upstream = await fetch(config.contactWebhookUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body,
    });

    const text = await upstream.text();
    return new Response(text, {
      status: upstream.status,
      headers: {
        "Content-Type":
          upstream.headers.get("Content-Type") ?? "application/json",
      },
    });
  } catch (error) {
    console.error("Failed to forward contact submission:", error);
    return Response.json({ error: "Failed to reach webhook" }, { status: 502 });
  }
}

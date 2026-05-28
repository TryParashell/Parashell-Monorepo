export const dynamic = "force-dynamic";

export async function GET() {
  const baseURL = (process.env.BASE_URL ?? "").replace(/\/+$/, "");
  const apiKey = process.env.OPENAI_API_KEY || "";

  try {
    const response = await fetch(`${baseURL}/models`, {
      headers: {
        ...(apiKey ? { Authorization: `Bearer ${apiKey}` } : {}),
      },
    });

    if (!response.ok) {
      const text = await response.text().catch(() => "");
      return Response.json(
        {
          models: [],
          error: `Model provider returned ${response.status}: ${text.slice(0, 200)}`,
        },
        { status: 200 },
      );
    }

    const data = await response.json();
    const models: string[] = (data.data ?? [])
      .map((m: { id: string }) => m.id)
      .sort((a: string, b: string) => a.localeCompare(b));

    return Response.json({ models });
  } catch (err) {
    const message =
      err instanceof Error ? err.message : "Unknown error";
    return Response.json(
      { models: [], error: `Failed to connect: ${message}` },
      { status: 200 },
    );
  }
}

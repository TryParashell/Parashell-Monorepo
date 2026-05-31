export const runtime = "edge"

type OpenAIModel = {
  id: string
  object?: string
  owned_by?: string
  created?: number
}

type ModelsResponse = {
  data?: OpenAIModel[]
}

export async function GET() {
  const apiKey = process.env.OPENAI_API_KEY
  const baseURL = process.env.OPENAI_BASE_URL

  if (!apiKey) {
    return Response.json(
      { error: "OPENAI_API_KEY is not set." },
      { status: 500 }
    )
  }

  const endpoint = `${baseURL.replace(/\/+$/, "")}/models`

  let upstream: Response
  try {
    upstream = await fetch(endpoint, {
      headers: {
        authorization: `Bearer ${apiKey}`,
        "content-type": "application/json",
      },
      cache: "no-store",
    })
  } catch (err) {
    return Response.json(
      {
        error: `Failed to reach models endpoint at ${endpoint}: ${
          err instanceof Error ? err.message : String(err)
        }`,
      },
      { status: 502 }
    )
  }

  if (!upstream.ok) {
    const detail = await upstream.text().catch(() => "")
    return Response.json(
      {
        error: `Models endpoint returned ${upstream.status} ${upstream.statusText}.`,
        detail: detail.slice(0, 500),
      },
      { status: 502 }
    )
  }

  const payload = (await upstream.json()) as ModelsResponse
  const models = (payload.data ?? [])
    .map((m) => ({
      id: m.id,
      ownedBy: m.owned_by,
      created: m.created,
    }))
    .filter((m) => typeof m.id === "string" && m.id.length > 0)
    .sort((a, b) => a.id.localeCompare(b.id))

  const defaultModel = process.env.OPENAI_CHAT_MODEL ?? models[0]?.id ?? null

  return Response.json({ models, defaultModel })
}

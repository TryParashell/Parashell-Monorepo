import { fetchLatestRelease, resolveRelease } from "~/lib/dropsite";

export async function GET() {
  const release = await fetchLatestRelease();
  if (!release) {
    return Response.json({ available: false }, { status: 200 });
  }
  return Response.json(
    { available: true, ...resolveRelease(release) },
    {
      status: 200,
      headers: { "cache-control": "public, max-age=300" },
    },
  );
}

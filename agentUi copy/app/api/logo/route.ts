import { authenticateRequest } from "@/lib/auth/access-token";

export const runtime = "edge";

export async function GET(request: Request) {
  const auth = await authenticateRequest(request);
  if (!auth.ok) {
    return auth.response;
  }

  const token = process.env.LOGO_DOTDEV_KEY;

  if (!token) {
    return Response.json(
      { error: "LOGO_DOTDEV_KEY is not set." },
      { status: 500 },
    );
  }

  const { searchParams } = new URL(request.url);
  const company = searchParams.get("company")?.trim();

  if (!company) {
    return Response.json(
      { error: "A non-empty company parameter is required." },
      { status: 400 },
    );
  }

  const sizeParam = Number.parseInt(searchParams.get("size") ?? "", 10);
  const size = Number.isFinite(sizeParam)
    ? Math.min(Math.max(sizeParam, 16), 512)
    : 64;

  const upstream = new URL(
    `https://img.logo.dev/name/${encodeURIComponent(company)}`,
  );
  upstream.searchParams.set("token", token);
  upstream.searchParams.set("format", "png");
  upstream.searchParams.set("size", String(size));
  upstream.searchParams.set("retina", "true");
  upstream.searchParams.set("fallback", "404");

  let logoResponse: Response;
  try {
    logoResponse = await fetch(upstream.toString(), { cache: "no-store" });
  } catch (err) {
    return Response.json(
      {
        error: `Failed to reach logo.dev: ${
          err instanceof Error ? err.message : String(err)
        }`,
      },
      { status: 502 },
    );
  }

  if (!logoResponse.ok) {
    return Response.json(
      { error: `logo.dev returned ${logoResponse.status}.` },
      { status: logoResponse.status === 404 ? 404 : 502 },
    );
  }

  const contentType = logoResponse.headers.get("content-type") ?? "image/png";
  const body = await logoResponse.arrayBuffer();

  return new Response(body, {
    status: 200,
    headers: {
      "content-type": contentType,
      "cache-control": "public, max-age=86400, s-maxage=604800, immutable",
    },
  });
}

/**
 * Everything the browser calls at /api/* is forwarded to the tutor server
 * from here, on the server side.
 *
 * A rewrite in next.config cannot add a header, and the access token must
 * never reach the browser — so the proxy lives in code instead. The page
 * knows only its own origin; the tutor URL, the token, the model key and
 * the database all stay behind it.
 */
// Trimmed: a value pasted into a dashboard often carries a trailing
// newline, and the server compares the token exactly.
const API = (process.env.LEARNOS_API || "http://127.0.0.1:8800").trim().replace(/\/+$/, "");
const TOKEN = (process.env.APP_TOKEN || "").trim();

// Audio and other binaries must stream, so never buffer or cache.
export const dynamic = "force-dynamic";

async function forward(req: Request, path: string[]) {
  // A deploy-time check: does this function actually see its configuration?
  // Reports only whether values are present, never what they are.
  if (path[0] === "__proxy") {
    // A fingerprint, not the token: enough to prove both sides hold the
    // same string, useless to anyone who sees it.
    const digest = await crypto.subtle.digest(
      "SHA-256", new TextEncoder().encode(TOKEN));
    const fp = [...new Uint8Array(digest)]
      .map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 10);
    return Response.json({
      api: API,
      hasToken: Boolean(TOKEN),
      tokenLength: TOKEN.length,
      tokenFingerprint: TOKEN ? fp : null,
    });
  }

  const url = new URL(req.url);
  const target = `${API}/api/${path.join("/")}${url.search}`;

  const headers = new Headers();
  for (const keep of ["content-type", "accept", "range"]) {
    const v = req.headers.get(keep);
    if (v) headers.set(keep, v);
  }
  if (TOKEN) headers.set("x-app-token", TOKEN);

  const method = req.method;
  const init: RequestInit = { method, headers, redirect: "manual" };
  if (method !== "GET" && method !== "HEAD") {
    // Pass the body through untouched: JSON and multipart uploads both.
    init.body = await req.arrayBuffer();
  }

  let upstream: Response;
  try {
    upstream = await fetch(target, init);
  } catch {
    return Response.json(
      {
        detail:
          "The tutor service did not answer. On a free plan it sleeps after " +
          "15 minutes idle and takes about a minute to wake — try again shortly.",
      },
      { status: 503 },
    );
  }

  const out = new Headers();
  for (const keep of ["content-type", "content-length", "content-range",
                      "accept-ranges", "cache-control"]) {
    const v = upstream.headers.get(keep);
    if (v) out.set(keep, v);
  }
  return new Response(upstream.body, { status: upstream.status, headers: out });
}

export async function GET(req: Request, ctx: { params: Promise<{ path: string[] }> }) {
  return forward(req, (await ctx.params).path);
}
export async function POST(req: Request, ctx: { params: Promise<{ path: string[] }> }) {
  return forward(req, (await ctx.params).path);
}
export async function DELETE(req: Request, ctx: { params: Promise<{ path: string[] }> }) {
  return forward(req, (await ctx.params).path);
}

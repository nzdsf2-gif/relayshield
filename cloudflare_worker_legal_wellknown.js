// RelayShield legal routes + Google Connected Apps domain verification.
// /terms and /privacy serve the EXISTING live legal pages from
// terms.relayshield.net and privacy.relayshield.net (single source of truth,
// no legal text duplicated or invented here). /.well-known/google-connected-apps
// serves the Google challenge token from a Worker secret, HTTP 200, no redirect.
const LEGAL_SOURCES = {
  "/terms": "https://terms.relayshield.net/",
  "/privacy": "https://privacy.relayshield.net/",
};
export async function handle(request, env, fetchImpl) {
  const url = new URL(request.url);
  const doFetch = fetchImpl || fetch;
  if (url.pathname === "/.well-known/google-connected-apps") {
    const token = env && env.GOOGLE_CONNECTED_APPS_TOKEN;
    const body = JSON.stringify({ verification_tokens: token ? [token] : [] });
    return new Response(body, { status: 200, headers: { "content-type": "application/json", "cache-control": "no-store" } });
  }
  const source = LEGAL_SOURCES[url.pathname];
  if (source) {
    const binding = url.pathname === "/terms" ? env.TERMS : env.PRIVACY;
    const upstream = binding ? await binding.fetch(new Request(source)) : await doFetch(source, { headers: { accept: "text/html" } });
    if (!upstream.ok) return new Response("Legal page temporarily unavailable", { status: 502 });
    const html = await upstream.text();
    return new Response(html, { status: 200, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=300" } });
  }
  return new Response("Not found", { status: 404 });
}
export default { fetch(request, env) { return handle(request, env); } };

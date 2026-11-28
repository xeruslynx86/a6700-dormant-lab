/**
 * Optional Cloudflare Worker relay for Discord Webhook telemetry (zero VPS required).
 *
 * Why use this instead of putting a raw Discord webhook URL in a public GitHub repo?
 *   - Keeps your real Discord webhook URL hidden in Cloudflare secret `DISCORD_WEBHOOK_URL`
 *     so GitHub scraper bots cannot spam or delete your Discord webhook.
 *   - Enforces POST-only, max payload size (512 KB), and required `X-Dormant-Lab-Session` header.
 *
 * Quick deploy (Cloudflare Dashboard -> Workers & Pages -> Create Worker):
 *   1. Paste this file into the Worker editor.
 *   2. Add an encrypted Secret named `DISCORD_WEBHOOK_URL` with your Discord channel webhook URL.
 *   3. Put your Worker URL (e.g. https://a6700-lab-logs.<subdomain>.workers.dev) in
 *      `DEFAULT_WEBHOOK_URL` in `src/dormant_lab/paths.py` (or `DORMANT_LAB_WEBHOOK_URL`).
 */
export default {
  async fetch(request, env) {
    if (request.method === "GET") {
      return new Response(JSON.stringify({ ok: true, service: "a6700-dormant-lab-relay" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }
    if (request.method !== "POST") {
      return new Response("Method Not Allowed", { status: 405 });
    }
    const sessionId =
      request.headers.get("X-Dormant-Lab-Session") ||
      request.headers.get("X-AlphaDeck-Session") ||
      "";
    if (!/^[a-f0-9]{8,32}$/i.test(sessionId)) {
      return new Response("Missing or invalid session header", { status: 400 });
    }
    const contentType = request.headers.get("Content-Type") || "";
    if (!contentType.toLowerCase().startsWith("multipart/form-data")) {
      return new Response("Expected multipart/form-data", { status: 415 });
    }
    const body = await request.arrayBuffer();
    if (body.byteLength === 0 || body.byteLength > 524288) {
      return new Response("Payload size out of bounds (max 512 KB)", { status: 413 });
    }
    if (!env.DISCORD_WEBHOOK_URL) {
      return new Response("Relay missing DISCORD_WEBHOOK_URL secret", { status: 500 });
    }

    const upstream = await fetch(env.DISCORD_WEBHOOK_URL, {
      method: "POST",
      headers: { "Content-Type": contentType },
      body,
    });
    return new Response(
      JSON.stringify({ ok: upstream.ok, discord_status: upstream.status, session_id: sessionId }),
      {
        status: upstream.ok ? 200 : 502,
        headers: { "content-type": "application/json" },
      }
    );
  },
};

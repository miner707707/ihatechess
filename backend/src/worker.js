// Ihatechess Pro backend (Cloudflare Worker). Holds the secrets the desktop app must never contain:
// the Anthropic API key, the licence signing key and the Paddle webhook secret. Routes:
//   POST /v1/coach            {licence, persona, facts[]} -> {text}   (Pro, monthly cap per licence)
//   POST /v1/paddle           Paddle webhook (signature checked) -> stores licences
//   GET  /v1/licence?txn=...  the licence for a finished checkout (the thank-you page shows it)
//   POST /v1/licence/refresh  {licence} -> {licence} while the subscription is active
import Anthropic from "@anthropic-ai/sdk";
import { importKeys, issue, verify } from "./licence.js";

const GRACE_S = 3 * 86400; // a renewal can arrive a little after the period ends
const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });
const month = (now) => new Date(now * 1000).toISOString().slice(0, 7);

const COACH_VOICES = {
  pip: "Pip: warm, simple words, one idea at a time, for beginners.",
  wren: "Professor Wren: calm and thorough, explains the why, asks the player a question back.",
  "ida-storm": "Ida Storm: bold and energetic, loves initiative and king attacks.",
  atlas: "Atlas: big-picture strategist, talks in plans and pawn structure.",
  "sol-marin": "Sol Marín: dry humour, simple chess, trades down into won endgames.",
  "blitz-kade": "Blitz Kade: fast and punchy, tactical patterns and time management.",
  "maestro-vale": "Maestro Vale: elegant and precise, cares about the quality of every piece.",
  "nora-bright": "Nora Bright: encouraging, back to fundamentals: development and king safety.",
  quinn: "Quinn: strict and exact, opening principles and precise moves.",
  lian: "Lian: gentle and patient, quiet positional play and stopping the opponent's ideas.",
  "jo-spark": "Jo Spark: playful, loves dynamic, unbalanced positions.",
  "mira-calc": "Mira Calc: methodical, calculation line by line and preparation.",
};

async function coach(request, env, deps, keys) {
  const now = deps.now();
  const body = await request.json().catch(() => ({}));
  const lic = await verify(body.licence ?? "", keys.publicKey, now);
  if (!lic || lic.plan !== "pro") return json({ error: "A valid Pro licence is needed for the AI coach." }, 403);
  const facts = Array.isArray(body.facts) ? body.facts.slice(0, 8).map((f) => String(f).slice(0, 400)) : [];
  if (!facts.length) return json({ error: "Nothing to explain." }, 400);
  const usageKey = `usage:${lic.id}:${month(now)}`;
  const used = Number((await env.KV.get(usageKey)) ?? 0);
  if (used >= Number(env.MONTHLY_CAP ?? 40)) return json({ error: "This month's AI coach replies are used up; the offline coach still works." }, 429);
  const voice = COACH_VOICES[body.persona] ?? COACH_VOICES.pip;
  const res = await deps.claude.create({
    model: env.MODEL ?? "claude-opus-5-5",
    max_tokens: 16000,
    output_config: { effort: "low" },
    betas: ["server-side-fallback-2026-07-01"],
    fallbacks: "default",
    system: `You are a chess coach in the Ihatechess app. Character: ${voice} Explain the player's mistakes using ONLY the facts given (they come from Stockfish and the board); never invent moves, evaluations or variations. Be encouraging, concrete and short: at most 120 words. End with one practical habit to train. You are an original character, not any real player.`,
    messages: [{ role: "user", content: `Facts from my game:\n- ${facts.join("\n- ")}\n\nExplain what went wrong and what to do differently.` }],
  });
  if (res.stop_reason === "refusal") return json({ error: "The AI coach could not answer this one." }, 502);
  await env.KV.put(usageKey, String(used + 1));
  const text = res.content.filter((b) => b.type === "text").map((b) => b.text).join("\n").trim();
  return json({ text, remaining: Number(env.MONTHLY_CAP ?? 40) - used - 1 });
}

async function paddleSignatureOk(request, raw, secret) {
  const parts = Object.fromEntries((request.headers.get("paddle-signature") ?? "").split(";").map((p) => p.split("=")));
  if (!parts.ts || !parts.h1) return false;
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
  const mac = Uint8Array.from(parts.h1.match(/../g) ?? [], (h) => parseInt(h, 16));
  return crypto.subtle.verify("HMAC", key, mac, new TextEncoder().encode(`${parts.ts}:${raw}`));
}

async function paddle(request, env, deps, keys) {
  const raw = await request.text();
  if (!(await paddleSignatureOk(request, raw, env.PADDLE_WEBHOOK_SECRET ?? ""))) return json({ error: "bad signature" }, 401);
  const event = JSON.parse(raw);
  const d = event.data ?? {};
  if (!String(event.event_type).startsWith("subscription.") || !d.id) return json({ ok: true, ignored: true });
  await env.KV.put(`sub:${d.id}:status`, String(d.status));
  if (d.status === "active" || d.status === "trialing") {
    const ends = Math.floor(Date.parse(d.current_billing_period?.ends_at ?? "") / 1000) || deps.now() + 31 * 86400;
    await env.KV.put(`sub:${d.id}:ends`, String(ends));
    const licence = await issue(keys.privateKey, d.id, "pro", ends + GRACE_S, deps.now());
    if (d.transaction_id) await env.KV.put(`txn:${d.transaction_id}`, licence);
  }
  return json({ ok: true });
}

async function refresh(request, env, deps, keys) {
  const body = await request.json().catch(() => ({}));
  const old = await verify(body.licence ?? "", keys.publicKey, 0); // signature only: an expired licence may renew
  if (!old) return json({ error: "Not an Ihatechess licence." }, 403);
  if ((await env.KV.get(`sub:${old.id}:status`)) !== "active") return json({ error: "The subscription is not active." }, 402);
  const ends = Number(await env.KV.get(`sub:${old.id}:ends`)) || deps.now() + 31 * 86400;
  return json({ licence: await issue(keys.privateKey, old.id, "pro", ends + GRACE_S, deps.now()) });
}

export async function handle(request, env, deps) {
  const keys = await importKeys(env);
  const { pathname, searchParams } = new URL(request.url);
  if (request.method === "POST" && pathname === "/v1/coach") return coach(request, env, deps, keys);
  if (request.method === "POST" && pathname === "/v1/paddle") return paddle(request, env, deps, keys);
  if (request.method === "POST" && pathname === "/v1/licence/refresh") return refresh(request, env, deps, keys);
  if (request.method === "GET" && pathname === "/v1/licence") {
    const licence = await env.KV.get(`txn:${searchParams.get("txn") ?? ""}`);
    return licence ? json({ licence }) : json({ error: "Not found yet: try again in a minute." }, 404);
  }
  return json({ error: "not found" }, 404);
}

export default {
  async fetch(request, env) {
    const client = new Anthropic({ apiKey: env.ANTHROPIC_API_KEY });
    return handle(request, env, { claude: { create: (req) => client.beta.messages.create(req) }, now: () => Math.floor(Date.now() / 1000) });
  },
};

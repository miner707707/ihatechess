// Backend tests: licences match the app's format, the coach route is gated and capped, Paddle webhooks are verified.
import { test } from "node:test";
import assert from "node:assert/strict";
import { issue, verify, importKeys } from "../src/licence.js";
import { handle } from "../src/worker.js";

const NOW = 1_800_000_000;
async function keypair() {
  const kp = await crypto.subtle.generateKey({ name: "Ed25519" }, true, ["sign", "verify"]);
  const pkcs8 = Buffer.from(await crypto.subtle.exportKey("pkcs8", kp.privateKey)).toString("base64");
  const raw = Buffer.from(await crypto.subtle.exportKey("raw", kp.publicKey)).toString("hex");
  return { pkcs8, raw };
}
class KV { constructor() { this.m = new Map(); } async get(k) { return this.m.get(k) ?? null; } async put(k, v) { this.m.set(k, v); } }
async function env(extra = {}) {
  const k = await keypair();
  return { LICENCE_PRIVATE_KEY: k.pkcs8, LICENCE_PUBLIC_KEY: k.raw, PADDLE_WEBHOOK_SECRET: "whsec", KV: new KV(),
           MODEL: "claude-opus-5-5", MONTHLY_CAP: "2", ...extra };
}
const post = (path, body, headers = {}) => new Request(`https://api.example${path}`,
  { method: "POST", body: typeof body === "string" ? body : JSON.stringify(body), headers: { "content-type": "application/json", ...headers } });

test("issue then verify; expired, tampered and wrong-key tokens fail", async () => {
  const e = await env();
  const keys = await importKeys(e);
  const token = await issue(keys.privateKey, "sub_1", "pro", NOW + 100, NOW);
  assert.equal((await verify(token, keys.publicKey, NOW)).id, "sub_1");
  assert.equal(await verify(token, keys.publicKey, NOW + 200), null);
  const [body, sig] = token.split(".");
  assert.equal(await verify(`${body}x.${sig}`, keys.publicKey, NOW), null);
  const other = await importKeys(await env());
  assert.equal(await verify(token, other.publicKey, NOW), null);
});

test("coach route: rejects bad licences, answers good ones, enforces the monthly cap", async () => {
  const e = await env();
  const keys = await importKeys(e);
  const lic = await issue(keys.privateKey, "sub_9", "pro", NOW + 1e6, NOW);
  const calls = [];
  const claude = { create: async (req) => { calls.push(req); return { stop_reason: "end_turn", content: [{ type: "text", text: "Keep your bishop safe." }] }; } };
  const deps = { claude, now: () => NOW };
  const ask = { licence: lic, persona: "pip", facts: ["12.Ba6 left your bishop on a6 where it can be won; Nf3 was the move."] };
  assert.equal((await handle(post("/v1/coach", { ...ask, licence: "forged.token" }), e, deps)).status, 403);
  const ok = await handle(post("/v1/coach", ask), e, deps);
  assert.equal(ok.status, 200);
  assert.equal((await ok.json()).text, "Keep your bishop safe.");
  assert.equal(calls[0].model, "claude-opus-5-5");
  assert.match(calls[0].messages[0].content, /Ba6/);
  await handle(post("/v1/coach", ask), e, deps);
  assert.equal((await handle(post("/v1/coach", ask), e, deps)).status, 429);
});

async function signed(secret, body, ts = "1800000000") {
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = Buffer.from(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(`${ts}:${body}`))).toString("hex");
  return `ts=${ts};h1=${mac}`;
}

test("paddle webhook: bad signature refused; a paid subscription gets a licence the thank-you page can fetch", async () => {
  const e = await env();
  const deps = { claude: null, now: () => NOW };
  const event = JSON.stringify({ event_type: "subscription.activated", data: { id: "sub_77", status: "active",
    transaction_id: "txn_5", current_billing_period: { ends_at: "2027-01-31T00:00:00Z" } } });
  assert.equal((await handle(post("/v1/paddle", event, { "paddle-signature": "ts=1;h1=00" }), e, deps)).status, 401);
  assert.equal((await handle(post("/v1/paddle", event, { "paddle-signature": await signed("whsec", event) }), e, deps)).status, 200);
  const res = await handle(new Request("https://api.example/v1/licence?txn=txn_5"), e, deps);
  const { licence } = await res.json();
  const keys = await importKeys(e);
  const lic = await verify(licence, keys.publicKey, NOW);
  assert.equal(lic.id, "sub_77");
  assert.ok(lic.expires > Date.parse("2027-01-31T00:00:00Z") / 1000);  // billing end plus grace
  const cancel = JSON.stringify({ event_type: "subscription.canceled", data: { id: "sub_77", status: "canceled" } });
  await handle(post("/v1/paddle", cancel, { "paddle-signature": await signed("whsec", cancel) }), e, deps);
  assert.equal((await handle(post("/v1/licence/refresh", { licence }), e, deps)).status, 402);
});

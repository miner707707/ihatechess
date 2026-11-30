// Pro licence tokens, same format as the app (src/chessvision/pro/licence.py):
// base64url(JSON {"exp","iat","id","plan"}) + "." + base64url(Ed25519 signature of that first part).

const enc = new TextEncoder();
const b64url = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const unb64url = (text) => Uint8Array.from(atob(text.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - (text.length % 4)) % 4)), (c) => c.charCodeAt(0));
const hexBytes = (hex) => Uint8Array.from(hex.match(/../g) ?? [], (h) => parseInt(h, 16));

// env.LICENCE_PRIVATE_KEY: PKCS#8, base64 (a Worker secret). env.LICENCE_PUBLIC_KEY: 32-byte raw key, hex
// (the same value as PUBLIC_KEY in the app's pro/keys.py).
export async function importKeys(env) {
  const privateKey = env.LICENCE_PRIVATE_KEY
    ? await crypto.subtle.importKey("pkcs8", unb64url(env.LICENCE_PRIVATE_KEY.replace(/\s+/g, "").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "")), { name: "Ed25519" }, false, ["sign"])
    : null;
  const publicKey = await crypto.subtle.importKey("raw", hexBytes(env.LICENCE_PUBLIC_KEY), { name: "Ed25519" }, false, ["verify"]);
  return { privateKey, publicKey };
}

export async function issue(privateKey, id, plan, expires, issued) {
  // Keys in sorted order and no spaces, like the app's json.dumps(sort_keys=True, separators=(",", ":")).
  const body = b64url(enc.encode(JSON.stringify({ exp: expires, iat: issued, id, plan })));
  const sig = await crypto.subtle.sign({ name: "Ed25519" }, privateKey, enc.encode(body));
  return `${body}.${b64url(sig)}`;
}

export async function verify(token, publicKey, now) {
  try {
    const [body, sig, extra] = String(token).trim().split(".");
    if (!body || !sig || extra !== undefined) return null;
    if (!(await crypto.subtle.verify({ name: "Ed25519" }, publicKey, unb64url(sig), enc.encode(body)))) return null;
    const d = JSON.parse(new TextDecoder().decode(unb64url(body)));
    const lic = { id: String(d.id), plan: String(d.plan), expires: Number(d.exp), issued: Number(d.iat) };
    return Number.isFinite(lic.expires) && lic.expires > now ? lic : null;
  } catch {
    return null;
  }
}

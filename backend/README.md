# Ihatechess backend (not deployed yet)

A small Cloudflare Worker that holds what the desktop app must never contain: the Anthropic API key, the Pro
licence signing key and the Paddle webhook secret. Free tier is enough to start.

| Route | What it does |
|---|---|
| `POST /v1/coach` | Checks the Pro licence and a monthly cap, then asks Claude to explain the mistakes the app found (facts only) in the chosen coach's voice |
| `POST /v1/paddle` | Paddle webhook (signature checked): a paid subscription gets a signed licence |
| `GET /v1/licence?txn=…` | The licence for a finished checkout (the thank-you page shows it to copy) |
| `POST /v1/licence/refresh` | A new licence while the subscription is active |

## Test

```bash
cd backend && npm install && npm test
```

## Go live (owner, with a parent/guardian where needed)

1. On your PC: `python tools/licence_tool.py keygen ~/ihatechess-licence-key.pem` (writes the public key into the app).
   Put the same public key (hex) in `LICENCE_PUBLIC_KEY` in `wrangler.toml`.
2. Cloudflare account (free): `npx wrangler login`, `npx wrangler kv namespace create ihatechess`, copy the id into `wrangler.toml`.
3. Secrets: `npx wrangler secret put ANTHROPIC_API_KEY`, `LICENCE_PRIVATE_KEY` (the PEM's base64 body), `PADDLE_WEBHOOK_SECRET`.
4. `npm run deploy`. Put the Worker's URL in the app's `config.json` as `"coach": {"ai_url": "…"}` (or ship it as the default).
5. Paddle: product "Ihatechess Pro" with $4.99/month and $39.99/year prices; webhook to `…/v1/paddle` for
   subscription events; checkout success URL pointing at a thank-you page that calls `/v1/licence?txn=…`.
6. In `src/chessvision/pro/keys.py`: `SALES_OPEN = True`, `BUY_URL = "<Paddle checkout link>"`; release an update.

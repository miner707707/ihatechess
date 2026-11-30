# Ihatechess 2.0: business and launch plan

Companion to the technical plan (`docs/superpowers/plans/2026-11-30-ihatechess-2.0.md`). Written 2026-11-30.
**Fees marked "published" come from the providers' published rates as summarised by the sources at the end;
check each provider's own pricing page before signing up. Everything marked "estimate" is my assumption.**

> No real payments, and no collecting customers' payment details, until the developer's parent/guardian has
> agreed and the legal, tax, payment-account and security steps in section 6 are done.

## 1. Free and Pro

| | Free | Pro ($4.99/month or $39.99/year) |
|---|---|---|
| Board, Stockfish analysis, arrows, evaluation bar | ✓ | ✓ |
| Paste PGN/FEN/Lichess link, full move review (Blunder…Brilliant), accuracy | ✓ | ✓ |
| Screen sync overlay, offline engine analysis | ✓ | ✓ |
| Coach explanations for the game on the board (offline, 2 coaches) | ✓ | ✓ |
| Chess.com sync of your game history (unofficial, public API) | | ✓ |
| All 12 coaches, AI conversations with a coach (needs internet) | | ✓ |
| Recurring weaknesses across games, opening report, progress over time | | ✓ |
| Personal training plan and saved improvement reports | | ✓ |
| Offline access to synced games and saved analysis | | ✓ |

**Honest limit:** Ihatechess is open source (GPLv3). The app checks a signed Pro licence, but anyone can rebuild
it without the check. What cannot be copied is the hosted AI coach (it runs on our server and checks the licence
there), plus convenience: the signed installer, updates and support. Pro should be sold on those.

## 2. Payment providers

| | Paddle | Lemon Squeezy | Stripe (direct) |
|---|---|---|---|
| Role | Merchant of record (sells for you, handles VAT/sales tax, chargebacks) | Merchant of record (now owned by Stripe; moving to Stripe Managed Payments) | Payment processor only: you handle VAT/sales tax |
| Fee | 5% + $0.50 per transaction (published) | 5% + $0.50 (published); +0.5% subscriptions, +1.5% non-US buyers, +1.5% PayPal | 2.9% + $0.30 US card (published); +1.5% international card, +1% currency conversion, Billing +0.7%, Tax +0.5% |
| Monthly + yearly subscriptions | Yes | Yes | Yes (Stripe Billing) |
| Payouts | Bank/PayPal; payout fees: check | US bank free, non-US bank 1%, PayPal $0.50 (US) or 3% capped $30; $50 minimum (published) | Free to own bank in supported countries |
| Refunds | Handled by Paddle (fee not returned: check) | Handled by Lemon Squeezy | You handle; fee not returned |
| Tax compliance | Included | Included | Your job (registrations, filings), Stripe Tax helps |
| Under 18 | Check terms | Check terms | Standard account from 13, but a legal guardian must become the owner before charges and payouts (Stripe help centre) |
| Integration effort | Checkout link + webhook → our backend issues the licence | Same, plus a built-in licence-key API | Most work (Billing + Tax + webhooks) |

**Recommendation:** Paddle (or Lemon Squeezy if its Stripe transition is settled when you sign up). A merchant
of record is the simplest setup that works with our architecture: a hosted checkout link on the website, one
webhook into the same small backend that runs the AI coach, and no VAT registrations. Stripe direct is cheaper
per sale but makes you responsible for tax in every country you sell to: not worth it at this size.

## 3. Earnings after payment fees (Paddle published rate)

Per subscriber: **$4.99/month → $4.24 kept (15.0% fee)**, **$39.99/year → $37.49 kept (6.3% fee)**. The fixed
$0.50 hurts small monthly payments; push the yearly plan. Lemon Squeezy keeps $4.22 (US) / $4.14 (non-US)
monthly and $37.29 / $36.69 yearly, before its 1% non-US payout fee.

| Pro subscribers | Monthly plan: gross / month | After fees | Yearly plan: gross / year | After fees / year |
|---:|---:|---:|---:|---:|
| 25 | $124.75 | $106.01 | $999.75 | $937.26 |
| 50 | $249.50 | $212.03 | $1,999.50 | $1,874.53 |
| 100 | $499.00 | $424.05 | $3,999.00 | $3,749.05 |
| 250 | $1,247.50 | $1,060.12 | $9,997.50 | $9,372.63 |
| 500 | $2,495.00 | $2,120.25 | $19,995.00 | $18,745.25 |
| 1,000 | $4,990.00 | $4,240.50 | $39,990.00 | $37,490.50 |

Prices are assumed tax-exclusive (the merchant of record adds VAT/sales tax on top where it applies).

## 4. Expenses (estimates)

| Item | Cost | Note |
|---|---|---|
| AI coach (Claude API) | per Pro user per month, 40 coach replies (≈2.5k input + 1.5k cached input + 1.2k output tokens each): **Opus 5.5 $1.37 · Sonnet 5.5 $0.69 · Haiku 5.5 $0.035** | Published API prices: Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50 per million tokens. Usage is an estimate; cap replies per month. Model choice is yours: quality vs cost |
| Backend (licence check + AI proxy) | $0 on Cloudflare Workers free tier; about $5/month beyond it | estimate, check current limits |
| Database / storage | $0: games and reports stay on the user's PC (SQLite); the backend stores only licences | |
| Payment processing | in section 3 | |
| Distribution and updates | $0: GitHub Releases, Actions, Pages (public repo) | |
| Domain ihatechess.io | ~$4/month | estimate |
| Code signing (optional) | ~$10/month | estimate; removes most SmartScreen warnings |

**Profit per month** (Paddle, Sonnet 5.5 for the AI coach, $15/month fixed):

| Pro subscribers | Monthly plan | Yearly plan (per month) |
|---:|---:|---:|
| 25 | $73.86 | $45.96 |
| 50 | $162.72 | $106.91 |
| 100 | $340.45 | $228.82 |
| 250 | $873.62 | $594.55 |
| 500 | $1,762.25 | $1,204.10 |
| 1,000 | $3,539.50 | $2,423.21 |

With Opus 5.5 the AI cost doubles (100 subscribers: −$68.60 → −$137.20 per month); with Haiku 5.5 it is almost nothing.

**Not everyone subscribes.** Free-to-paid conversion for apps like this is commonly a few percent (estimate):

| Active free users | 1% convert | 2.5% | 5% |
|---:|---:|---:|---:|
| 1,000 | 10 | 25 | 50 |
| 5,000 | 50 | 125 | 250 |
| 20,000 | 200 | 500 | 1,000 |

So 100 Pro subscribers needs roughly 2,000–10,000 active users. Plan for months of free growth first.

## 5. Coaches (original characters, no real players)

Inspired by teaching styles only; no real names, photos or likeness, no implied endorsement.

| Coach | Focus | Voice | Stage |
|---|---|---|---|
| Pip | Beginner-friendly: one idea at a time | Warm, simple words, celebrates small wins | 2 (polished) |
| Professor Wren | Detailed teaching: the "why" behind every move | Calm, thorough, asks questions back | 2 (polished) |
| Ida Storm | Attacking chess: initiative, king attacks | Bold, energetic | 2 (polished) |
| Atlas | Strategy: plans, pawn structure | Big-picture, measured | 2 (polished) |
| Sol Marín | Endgames and simplicity | Dry humour, "trade down and win" | 2 (polished) |
| Blitz Kade | Tactics and speed: patterns, time management | Fast, punchy | 2 (polished) |
| Maestro Vale | Positional understanding: piece quality | Elegant, precise | 6 |
| Nora Bright | Fundamentals: development, king safety | Encouraging | 6 |
| Quinn | Precision and opening principles | Strict, exact | 6 |
| Lian | Quiet positional play, prophylaxis | Gentle, patient | 6 |
| Jo Spark | Dynamic, unbalanced positions | Playful | 6 |
| Mira Calc | Calculation and preparation | Methodical | 6 |

Each has a badge (piece glyph + palette colour), a focus list that decides which mistakes it raises first, and a
fixed tone so it stays the same character across sessions.

## 6. Before taking money: checklist

1. Parent/guardian agrees and, where the provider needs it, owns or co-signs the seller account.
2. Seller account with Paddle or Lemon Squeezy (identity and bank details belong to the account owner).
3. Terms of sale, refund policy and an updated privacy page (what the AI backend receives, how long it keeps it).
4. Backend live: licence issuing from webhooks, licence check, AI proxy with per-user monthly caps, secrets only in the backend.
5. Test purchases in the provider's sandbox; refund and cancel flows tested.
6. Tax: the merchant of record collects VAT/sales tax; income tax on payouts is the account owner's, so ask an accountant.

## 7. Marketing and launch

**Principles:** show the real app, real games and real mistakes; no fake reviews, testimonials, follower counts
or invented results; disclose that it is our own app; follow each community's self-promotion rules; never
present the app as a way to get engine help in live games (fair play). Mention Chess.com only as
"works with your public Chess.com games (unofficial)", without its logo.

**Visual identity:** cream #F3E3BF, ink #23110D, bronze #8A5A2B, red #A4161A; Anton headlines, Work Sans
captions; the dark studio photos and the coach badges; end card "IHATECHESS · free download · link in bio".

**Channels:** TikTok, YouTube Shorts, Instagram Reels (same vertical video, captions adapted); Reddit only where
promotion is allowed (r/SideProject, r/opensource, r/Python showcase threads; in r/chess and r/chessbeginners
only through their rules and threads); chess Discord servers that allow showcases; Lichess and Chess.com forums
in their "software" sections.

**Content pillars:** coach reactions to real blunders (6 coaches, same position, different advice);
"rate my sacrifice" with the review badges; 20-second analysis demos; before/after (your accuracy over a month,
only with real data from consenting players); Chess.com sync demo; desktop app tour; 2.0 feature reveals.

**Scripts (15–30 s):**
1. *"The same blunder, six coaches."* Hook: board with a hung queen, text "6 coaches react". Cut to each badge with one line (Pip: "Every piece needs a bodyguard."; Blitz Kade: "That's a two-move trick. Spot it in one."; Sol Marín: "Or trade queens and go home."). End card.
2. *"I hate chess (I analysed 400 of my games)."* Screen capture: sync → Progress chart → "you hang pieces after move 30". Voice-over: "Turns out I don't hate chess. I hate time trouble." End card.
3. *"Brilliant or blunder?"* Show a sacrifice, pause 2 s for comments, reveal the badge.
4. *"Free chess app with no account."* 20-second desktop tour: paste PGN, arrows, review, coach. "Free. Open source. Link in bio."

**Captions and hashtags:** "Six coaches, one blunder. Who's right? 🧠♟️ Free app, link in bio."
`#chess #chesstok #chesstips #chessblunders #learnchess #chessimprovement #ihatechess` (3–5 per post; vary them).

### 30-day launch calendar

| Days | Phase | Posts |
|---|---|---|
| 1 | Teaser | "Something's coming for people who hate chess" (dark studio photo, logo) on all three |
| 2–3 | Teaser | Blunder of the day with the 1.0 review badges; reply to comments |
| 4 | Teaser | Coach silhouettes: "6 coaches. Different opinions." |
| 5–6 | Teaser | "Brilliant or blunder?" polls (script 3) |
| 7 | Teaser | Countdown: "2.0 in two weeks"; start email/Discord waitlist on the website (no tracking) |
| 8 | Reveal | Coach Pip intro + one real explanation |
| 9 | Reveal | Professor Wren intro |
| 10 | Reveal | Chess.com sync demo (unofficial, public games) |
| 11 | Reveal | Ida Storm intro |
| 12 | Reveal | Progress dashboard demo |
| 13 | Reveal | Atlas intro |
| 14 | Reveal | Offline mode: airplane mode on, still analysing |
| 15 | Reveal | Sol Marín intro |
| 16 | Reveal | Blitz Kade intro |
| 17 | Reveal | Script 1 "same blunder, six coaches" |
| 18 | Reveal | Desktop installer and auto-update in 15 s |
| 19 | Reveal | Free vs Pro explained honestly |
| 20 | Reveal | Behind the scenes: how the coach finds your recurring mistakes |
| 21 | Reveal | "Tomorrow." Coaches' badges in a row |
| 22 | **Launch** | Release update on GitHub + website; launch video (script 4) everywhere; r/SideProject and r/opensource posts; Discord showcases |
| 23 | Follow-up | Answer every comment with short reply videos |
| 24 | Follow-up | Script 2 with the developer's own games |
| 25 | Follow-up | Viewer-submitted blunder (with permission) reviewed by two coaches |
| 26 | Follow-up | Bug-fix update note; thank early users (real numbers only) |
| 27 | Follow-up | "Brilliant or blunder?" round 2 |
| 28 | Follow-up | Tutorial: import your Chess.com games in 30 s |
| 29 | Follow-up | Coach duel: Ida Storm vs Sol Marín on one position |
| 30 | Review | Look at what got watched and shared; plan next month; still no paid ads until organic posts convert |

**Before paid ads:** grow with 1 short video a day, reply to comments, collaborate with small chess creators
(free Pro codes, clearly marked as sponsored where the platform requires it). Spend on ads only after a post
format reliably brings downloads.

## Sources

- Paddle: [toolradar.com MoR fees 2026](https://toolradar.com/guides/merchant-of-record-fees-compared), [cfopresso.com Paddle pricing](https://cfopresso.com/blog/paddle-pricing), [stackscored.com Paddle](https://www.stackscored.com/pricing/saas-billing/paddle/)
- Lemon Squeezy: [lilachbullock.com fees and payouts](https://www.lilachbullock.com/lemon-squeezy-fees-and-payouts/), [swell.is pricing](https://www.swell.is/content/lemon-squeezy-pricing), [dodopayments.com review](https://dodopayments.com/blogs/lemonsqueezy-review)
- Stripe: [swipesum.com Stripe fees 2026](https://www.swipesum.com/insights/guide-to-stripe-fees-rates-for-2025), [getcostiq.com Stripe pricing](https://getcostiq.com/pricing/stripe/), [Stripe age requirement](https://support.stripe.com/questions/age-requirement-to-create-a-stripe-account)
- Claude API prices: Anthropic model pricing table (claude-api reference, cached 2026-11-03)

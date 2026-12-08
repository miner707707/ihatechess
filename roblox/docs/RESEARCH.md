# iHateChess: Roblox Growth and Competition Research

Date: 2026-12-08. Method: web search snippets only; pages were not fetched in full. Third-party tracker numbers are approximate snapshots and the trackers disagree with each other. Anything not backed by a URL is marked "not found" or labelled as our own hypothesis.

## 1. Competitors

| Game | Numbers found | Notes |
|---|---|---|
| RoChess! (id 10768845402) | 74.1% liked, 18.5M visits, 8.9K playing at capture ([rolearn](https://rolearn.dev/games/10768845402/)); peak CCU 12.5K, 17.4M visits ([rotrends](https://www.rotrends.com/game/10768845402/RoChess)) | Pitched as fast, rated chess vs real people. Player praise and complaints: not found. |
| Chess! (id 2283649692) | 115.3M visits, all-time peak 3K CCU ([rowatcher](https://rowatcher.com/games/2283649692/chess)) | Huge visit count, small current CCU. Reviews: not found. |
| Chess Club (Aureus, id 7266261686) | Peak CCU 4.6K, 22M visits, 74.3% rating ([rotrends](https://rotrends.com/game/7266261686/Chess-Club)) | Reviews: not found. |
| Chess Islands | Advertises free game review ("excellent / inaccurate" moves) ([Roblox page](https://www.roblox.com/games/79220012093766/Chess-Islands)) | Closest to our post-game review idea. |
| DevForum hobby chess builds | One creator says these board games suit "vibe/hangout places"; a serious chess experience needs time controls and no piece-selection cooldown ([DevForum](https://devforum.roblox.com/t/feedback-on-my-take-on-a-chess-game/2426538)) | Single post, not a survey. |

Takeaways:
- Chess on Roblox has real demand: 3 of 4 titles have 18M or more visits.
- No source I found gives structured player praise or complaints. Treat that as a gap and run our own playtest feedback.
- From the one DevForum post, correct clocks and no selection cooldown are baseline.
- Hypothesis, not sourced: a meme/personality layer is unclaimed. None of the listings found above lead with it.

## 2. Top 10 differentiators for iHateChess (our proposals)

1. Reaction banners (BRILLIANT MOVE!!, BLUNDER, YOU GOT COOKED) as the identity of every game.
2. Emoji over threatened pieces, so beginners see danger instantly.
3. Shareable "cooked" moments: auto-clip the worst blunder and best move of each game.
4. Free post-game review with category badges (Chess Islands shows demand for review).
5. 3D social lobby with spectator stands, so games are watched, not just played.
6. Puzzles themed as "unblunder this".
7. Ranked Elo with named, funny rank titles.
8. Cosmetics only, no pay-to-win. Stated openly in the description.
9. Short time controls (1 to 3 min) as the default queue.
10. Bot practice with the same banners, so the first game does not need a human.

## 3. Onboarding: first 60 seconds (hypothesis, informed by Roblox guidance)

Roblox's docs define the FTUE as the first few minutes and say to limit drop-off between steps; they also recommend using Experiments to find drop-off points ([onboarding](https://create.roblox.com/docs/production/game-design/onboarding)). Roblox says low D1 usually means players are confused or not getting to fun fast enough ([retention](https://create.roblox.com/docs/production/analytics/retention)).

- 0 to 5s: spawn straight at a board. No menu wall.
- 5 to 20s: guided bot game, one scripted blunder by the bot so the player gets a banner immediately.
- 20 to 45s: player makes a first move and gets a reward (BRILLIANT MOVE!! plus a cosmetic).
- 45 to 60s: an invite-friend prompt, and an unranked queue with a bot fallback if no human is found fast.
- Track funnel steps per step as analytics events, A/B with Experiments.

## 4. Retention loops

Roblox frames it as: core loop and FTUE for D1, progression for D7, endgame for D30; reward core-loop completion with feedback, currency, items and achievements ([retention](https://create.roblox.com/docs/production/analytics/retention)).

- D1: instant rematch, one-tap queue, banners.
- D7: Elo ladder, rank titles, daily puzzle, badges for milestones.
- D30: seasons with a cosmetic track, clubs/groups with a leaderboard.
- Note that Roblox's Creator Rewards program pays on 10+ minutes of engagement for qualifying spenders ([creator rewards](https://create.roblox.com/docs/creator-rewards)), so session length has a payoff beyond retention. Chess games are short, so a queue-to-rematch chain helps.
- Daily-reward/streak best practice from Roblox docs: not found.

## 5. Organic growth mechanics that fit Roblox rules

- Invite prompt: `SocialService:PromptGameInvite()`; call `CanSendGameInviteAsync` first because ability varies by platform and player; read launch data via `Player:GetJoinData()` ([invite prompts](https://create.roblox.com/docs/production/promotion/invite-prompts)). Prompt after a win or a funny blunder, never at spawn.
- Share-worthy replay moments: a "cooked of the game" card, with a recording-friendly camera for TikTok/Shorts (our idea).
- Group rewards: a Roblox group join bonus cosmetic, plus club leaderboards.
- Badges: first win, first blunder, first brilliant, 100 games (badges are standard Roblox features; specific doc not fetched).
- Short-form content: no data found on "blunder meme" trends. What I found is general: ideal TikTok length of 11 to 17s from internal data in 2021 per a critique piece ([lichess blog](https://lichess.org/@/saychessclassical/blog/are-we-tiktokificating-chess/XAguzJzY)), and common formats being pranks, puzzles and commentary ([chess.com](https://chess.com/article/view/terrific-tiktoks-chess-players-will-love)). Sub-20s clips of banner moments are consistent with this; the performance claim is untested.
- Do not post social media links inside the experience: Roblox is prohibiting this, with an exception for official paid ads ([Roblox newsroom](https://about.roblox.com/newsroom/2025/11/roblox-requires-age-checks-limits-minor-and-adult-chat)). Check the current wording before launch.

## 6. Thumbnail and icon guidance

Per Roblox docs ([icons](https://create.roblox.com/docs/production/publishing/experience-icons), [thumbnails](https://create.roblox.com/docs/production/publishing/thumbnails), [staff tips](https://devforum.roblox.com/t/5-tips-from-roblox-staff-to-get-the-most-out-of-thumbnail-personalization/3471689)):
- Icon: 512x512, check it at about 150x150; distinctive art that shows what to expect; must pass moderation.
- Thumbnails: 16:9, ideally 1920x1080; reorder, and add alt text.
- Personalization needs 2 or more active thumbnails. Staff advice: wait at least 7 days or until the next update before changing settings; more thumbnails can give bigger gains.
- Our direction: icon is a single piece with a big banner word (BLUNDER) and one expressive piece; thumbnails show the 2D board with a banner, the 3D lobby, and the cosmetics. Thumbnail CTR benchmarks: not found.

## 7. Launch checklist

- [ ] Complete the Maturity & Compliance Questionnaire honestly; missing or inaccurate info restricts playability ([content maturity](https://create.roblox.com/docs/production/promotion/content-maturity)).
- [ ] Check that "💀", "COOKED" and similar text fits the answers you give; the labels are your answers, not the genre.
- [ ] Icon plus at least 3 thumbnails, alt text added, tested at small size.
- [ ] Invite flow tested on PC, phone and console (eligibility differs).
- [ ] Analytics events for the onboarding funnel; Experiments plan.
- [ ] Odds/item screens reviewed against the random-items policy (see section 8), or no random items at all.
- [ ] Description states: cosmetics only, no pay-to-win.
- [ ] Moderation check of all banner text, emoji and chat strings (filter text via Roblox text filtering).
- [ ] Soft-launch with a small group, fix clocks and cooldown issues, then public.

## 8. Policy constraints

- Content maturity: questionnaire required. Experiences without a label risk moderation, and labels can be re-reviewed after abuse reports ([content maturity](https://create.roblox.com/docs/production/promotion/content-maturity)). Roblox says it will hide unrated experiences from kids 12 and under by default ([newsroom](https://about.roblox.com/newsroom/2025/11/roblox-requires-age-checks-limits-minor-and-adult-chat)). Not found: exact current label timeline; check the DevForum notice ([unrated experiences](https://devforum.roblox.com/t/important-updates-unrated-experiences-and-changes-to-experience-pages/3899317)).
- Paid random items (covers Robux and in-game currency bought with Robux): list all outcomes with exact percentages totalling 100%, recalculate per-user if an outcome can be won once, explain boosts such as luck or pity before purchase, and use `ArePaidRandomItemsRestricted` and `PolicyService` for restricted users ([paid random items](https://create.roblox.com/docs/production/monetization/paid-random-items)). Simplest compliant path: sell cosmetics directly at fixed prices, no loot boxes.
- Chat and age: age checks are required to chat, with chat limited to similar age groups, and under-13 chat is strictly filtered ([newsroom](https://about.roblox.com/newsroom/2026/01/roblox-age-checks-required-to-chat)). Design the lobby so the game works without chat: emotes and quick-chat reactions.
- Under-13 specific monetization or ad rules: not found in this research. Read the Roblox policy pages directly before launch.
- Banner text like "YOU GOT COOKED" and a skull emoji is mild, but evaluate against Community Standards. This is our judgement, not sourced.

# IHATECHESS Roblox overhaul, items 1-7: design

Source: the user's "Complete Game Overhaul" brief (2026-12-09). The user said "just fix", so the
approach below was not approved separately.

## Intent
Make IHATECHESS feel like its own funny, competitive, shareable chess brand instead of a menu
around a board. Keep everything that already works. Don't fake any stats or features.

## Approach (picked)
Extend the existing modules in place: Config (data), Fx (effects), Match, Menu and Replay (UI).
There are no new frameworks. Considered and rejected:
- A rewrite into a component library: it touches every file for no gain the user sees.
- Server-side reaction picking: it adds network traffic, and lines are cosmetic, so the client picks them.

## Items
1. **Match screen.** Resign confirmation and the low-time pulse already exist. Add:
   - captured pieces and material lead on each player card (from the FEN);
   - a flip-board button;
   - compact move rows (26 px).
2. **Home dashboard.** A profile card: avatar thumbnail, name, rank badge, rating, level XP bar
   and win streak. Also a daily puzzle card (done or not) and the last 5 matches from
   `profile.history`. All data is real profile data.
3. **Reactions.** Each `Config.Events` entry gets a `lines` pool of `{text, rarity}`.
   - Rarity is common, rare or legendary, weighted 70/25/5. Legendary lines are gold with a tag.
   - Never repeat the previous line for the same event.
   - Banner cooldown is 1.2 s: during cooldown only the sound plays.
   - The existing settings switch banners, shake and sounds off.
   - Ranked games still only get `publicEvents` from the server, so no grades or engine hints are shown.
4. **Highlights.**
   - A title card is picked from the biggest moment.
   - Quiet stretches jump straight to the next turning point, keeping a 2-move run-up.
   - At big moments: a move arrow, then a freeze-frame dim plus the existing zoom and banner.
   - Playback buttons: Pause, Again, Hide UI, and a 9:16 vertical layout for recording.
   - Nothing claims to export video.
5. **Results screen.**
   - The title animates in.
   - Stat chips show my Brilliant, Best, Mistake and Blunder counts from the server review.
   - Also shown: match duration (measured on the client) and the rating change.
   - Accuracy is not shown: no reliable per-game formula on the server yet.
   - Four buttons: Rematch, New Game, Highlights, Analyze.
   - Analyze is a step-through review: board, my labels, and an arrow for the engine's best
     move (`bestUci`).
6. **Progression and cosmetics.**
   - Ranks: Bronze 0, Silver 900, Gold 1200, Platinum 1500, Diamond 1800, Master 2000,
     Grandmaster 2200, Chess Demon 2400.
   - New titles: Certified Blunderer, Professional Pawn, Queen Enjoyer, The Grandblunderer, Chess Demon.
   - 7 board themes for coins: Classic Tournament, Neon Cyberpunk, Medieval Kingdom, Lava, Void,
     Luxury Gold, Retro Arcade. Every theme keeps readable light/dark contrast.
7. **Bot personalities.** Each AI level gets an avatar emoji, a bio and short trash-talk lines
   (start, capture, check, win, lose). The server sends the level index; the client shows a
   speech bubble by the bot's card, with a cooldown.

## Non-goals / anti-goals
- No new game modes (Chess960, Chaos) in this pass.
- No Robux.
- No fake accuracy or fake player counts.
- No hints in ranked.

## Left to the builder
Exact layout pixels, animation timings and line wording within the brief's tone.

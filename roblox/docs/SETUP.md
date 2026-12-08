# iHateChess on Roblox: setup in Roblox Studio

The game is plain source files synced into Studio with **Rojo**. Nothing here is published;
publishing and any Robux spending stay with the owner.

## 1. Tools (on your Windows PC)
1. Install Roblox Studio.
2. Install Rojo: in Studio open the **Creator Store**, search "Rojo", install the official
   plugin by `rojo-rbx`. Install the Rojo command-line tool from https://rojo.space/docs/v7/getting-started/installation/
   (Rokit or Aftman, or the release zip).
3. Get the code: `git clone https://github.com/miner707707/ihatechess` then `git checkout roblox`.

## 2. Sync the project
```bash
cd ihatechess/roblox
rojo serve
```
In Studio: new **Baseplate** place → Plugins → Rojo → **Connect**. The scripts appear in
ReplicatedStorage.Shared, ServerScriptService.Server/Tests and StarterPlayerScripts.Client.
Save the place (File → Save to Roblox, keep it private).

Or build a place file without Studio running: `rojo build -o iHateChess.rbxlx`, then open it.

## 3. Turn on services (Game Settings, needs the place saved to Roblox)
* Security → **Enable Studio Access to API Services** (DataStores, MemoryStores in Studio).
* Security → **Allow Third Party Teleports**: off (not needed; teleports stay inside this game).
* Avatar: R15 is fine.

## 4. Upload assets (optional; the game works without them)
Without uploads, pieces show as chess glyph text and there is no sound.
1. Studio → View → **Asset Manager** → Bulk Import:
   * `roblox/assets/pieces/papercut/*.png` (and `cburnett/` if you want a second set)
   * `roblox/assets/sounds/*.ogg`
   * `roblox/assets/logo.png`
2. Right-click each asset → Copy Asset ID, paste as `"rbxassetid://<id>"` into
   `src/shared/Assets.lua` under the same name (file `wK.png` → key `wK`, `blunder.ogg` → `blunder`).
3. Credits: the Papercut set is CC BY 4.0 (Nikolay Anzarov / Kosal Sen). Keep the credit in the
   game description and in the Settings → Credits text. The cburnett set's licence is in its folder.

## 5. Run the tests
See `docs/TESTING.md`. Short version: press **Play** in Studio; the test runner in
ServerScriptService.Tests prints PASS/FAIL lines in the Output window.

## 6. Monetization (off)
All sales are coins earned by playing. Developer product / game pass ids in `src/shared/Config.lua`
are 0, which keeps Robux sales switched off. Do not switch them on until payments are sorted out
with a parent/guardian where required, and until the item list follows Roblox's current
monetization policies (cosmetic only; no paid random items).

## 7. Before publishing (owner only)
* Fill in the Experience Questionnaire (maturity), description with credits, icon and thumbnails
  from `roblox/promo/`.
* Test with 2+ players: Studio → Test → Clients and Servers → 2 players.
* Cross-server matchmaking and DataStores only work in a published place (or with API access on).

# Shop Upgrades

A standalone Rogue Duelist 0.2.69 mod for solo and cooperative Tag runs. Adds a **Shop upgrades** button beside the shop's reference buttons.

| Upgrade | Each tier | Tier 1 | Tier 2 | Tier 3 | Maximum bonus |
| --- | --- | ---: | ---: | ---: | --- |
| Relic Shelf | +1 relic slot | 100 | 200 | 350 | +3 relics |
| Card Display | +2 single-card slots | 60 | 120 | 200 | +6 singles |
| Booster Rack | +1 booster pack | 80 | 160 | 260 | +3 packs |

All prices are coins. Upgrades are shared in Tag and persist for the current run, including rerolls and saved checkpoints. On purchase, the mod adds the new slots to the current shop without moving any existing cart indices. Future restocks include the purchased bonuses. One level of each upgrade is sold per stock, with the next tier offered after a reroll or next shop. The additional slots are stocked from available eligible native cards, relics and packs, using the game's filters/rarity and native prices; a depleted eligible pool may offer fewer items.

### Installation and automatic updates

Download the installable ZIP from [GitHub Releases](https://github.com/gigabit101/ShopUpgrades/releases). After installation, the game's Mods menu checks this GitHub repository for new releases and displays available updates. The in-game changelog describes each release. Both Tag players should update to the same version and restart before joining.

Push a version tag matching `mod.json` (for example, `v1.0.0`) to run the regression tests, build the ZIP and publish a GitHub release automatically.

### How to buy
1. Install the ZIP using the game's Mods menu, trust the code, enable and restart. Both Tag players need the same version enabled and in the same mod order.
2. Open Shop upgrades while in a shop. Add desired tiers to the existing cart.
3. Click Checkout selected or use the regular Buy button. Tag uses the normal native shared-cart approval and both players must press Buy. All selected cart items use the same checkout.
4. Purchased tiers are displayed in the popup; new slots are shown in the regular shelves.

Before the first new stock after enabling the mod in an existing run, upgrade offers may not be available; they appear after a restock or reroll. No real-money currency is involved. Upgrades do not override fixed-deck shopping restrictions, the no-relic challenge or LP-payment curses. Already purchased slots persist for the run subject to the applicable native shop restrictions. Cards, relics, decks and saved replay formats are not changed.

### Source and tests
- Python wraps the native mod-item purchase and Tag shared-state sync/view only after checking their interfaces. Normal coin debit, cart approvals, sold flags, save and checkpoint are native.
- JavaScript builds a small popup and uses native shop cart handlers. No direct guest network requests or alternate purchase endpoints.
- Run tests with `python tests/test_upgrades.py` and `node tests/test_ui.mjs`. Native integration was tested locally using installed 0.2.69 campaign modules with Relic Atlas, Tag Teamwork, Tag First Vote and Tag Packet Compact; no live multiplayer room was joined or game files modified.
- Run `./build.ps1` to build an installable ZIP. Only the manifest, README and two runtime code files are packaged.

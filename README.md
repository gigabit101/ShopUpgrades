# Shop Upgrades

A standalone Rogue Duelist mod for solo and cooperative Tag runs. Adds a **Shop upgrades** button beside the shop's reference buttons.

| Upgrade | Each tier | Tier 1 | Tier 2 | Tier 3 | Tier 4 | Tier 5 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Relic Shelf | +1 relic slot | 25 | 100 | 175 | 275 | 400 |
| Card Display | +2 single-card slots | 15 | 60 | 100 | 150 | 225 |
| Booster Rack | +1 booster pack | 20 | 80 | 130 | 200 | 300 |
| Bargain Bin | +1 discounted card/relic slot | 20 | 80 | 140 | — | — |
| Specialist Counter | +1 archetype-matched single | 28 | 110 | 180 | — | — |
| Premium Display | +1 Ultra card/rare relic slot | 35 | 140 | 225 | — | — |
| Reservation Desk | +1 reserved card or pack | 25 | 100 | 175 | — | — |
| Reroll Pass | 10% off paid rerolls | 25 | 100 | 175 | — | — |
| Pack Workshop | +1 card per ordinary booster | 35 | 140 | 225 | — | — |
| Pawn Shop | +10 card sales per shop visit | 15 | 40 | 75 | — | — |

All prices are coins at the default 100% price setting (50% of the previous base prices, rounded up). By default each track has three tiers; tiers four and five are optional for the three original shelves. Upgrades are shared in Tag and persist for the current run, including rerolls and saved checkpoints. On purchase, the mod adds the new slots to the current shop without moving any existing cart indices. Future restocks include the purchased bonuses. One level of each upgrade is sold per stock, with the next tier offered after a reroll or next shop. The additional slots are stocked from available eligible native cards, relics and packs, using the game's filters/rarity and native prices; a depleted eligible pool may offer fewer items.

### New shop services

- **Bargain Bin:** additional native card or relic at 30% off its normal shop price. The eligible pool determines which products are available.
- **Specialist Counter:** dominant selected-deck archetypes determine the extra singles (at least two selected cards and at least half the strongest family) (Tag alternates both players' actual decks where eligible). No unrelated filler if the matching pool is exhausted.
- **Premium Display:** extra actual Ultra Rare cards or rare eligible relics, not ordinary filler. Premium and specialist slots are identified by small stock labels.
- **Reservation Desk:** use the lock button on a single or pack to reserve it through rerolls and subsequent shops. Preserves its advertised price and pack contents; buying or releasing it frees capacity. Invalid/over-limit products or products without a compatible stock slot may be released. The count is shared in Tag.
- **Reroll Pass:** 10%, 20% or 30% off the native paid reroll price. Existing free rerolls remain free.
- **Pack Workshop:** up to three extra distinct eligible cards in ordinary shop booster packs, drawn from their native pools. Already reserved or X-Rayed packs are frozen; forced/opponent packs, random seeded packs and authored multi-slot pack layouts are excluded. The shop badge shows the added quantity. Opening packs outside the shop is unchanged.
- **Pawn Shop:** open Sell cards from the first shop, no purchase required. Browse card artwork in a responsive gallery, search or sort spare physical copies by name, quantity or sale value, select several cards (including multiple copies), adjust quantities with the minus button, and confirm the combined coin total. Selection persists across search, sort and pages. Sales run one at a time through the native game, stopping if the shared shop state or eligibility changes; already confirmed sales remain permanent. Receive 3 coins (5 for Ultra Rares), with 10 sales free per shop visit, increasing to 20/30/40 with paid upgrades. Previously sold cards still count toward the expanded limit. Rerolls and reloading do not reset the limit. Active and saved deck cards, signature cards, golden cards, misprints and starred favourites (Marked Yes) cannot be sold. All copies of a starred card are protected; cards marked No are still eligible if otherwise spare. In Tag both players share the allowance and coins, but only sell their own spare copies. Selling permanently removes that copy; locked checkout, active trade, pending choices and a full wallet block sales.

### Installation and automatic updates

Download the installable ZIP from [GitHub Releases](https://github.com/gigabit101/ShopUpgrades/releases). After installation, the game's Mods menu checks this GitHub repository for new releases and displays available updates. The in-game changelog describes each release. Both Tag players should update to the same version and restart before joining.

Push a version tag matching `mod.json` (for example, `v1.0.0`) to run the regression tests, build the ZIP and publish a GitHub release automatically.

### Mod options

Open **Options…** beside Shop Upgrades in the game's Mods menu. Choose a global upgrade price multiplier (25%, 50%, 75%, 100%, 125%, 150% or 200%) and a separate maximum for each shelf (disabled or 1–5 tiers for the original shelves; disabled or 1–3 for new services). Existing purchased tiers never disappear if the limit is lowered. Newly stocked offers use the selected settings, while already stocked offers retain their advertised prices. In v1.2.8 all base prices are halved; if you previously set 50%, select 100% to keep that balance. On reopening a saved shop, uncommitted unsold upgrades migrate to the lower prices using their originally advertised multiplier. Locked or selected Tag carts retain advertised prices. Pawn Shop Disabled still prevents new access and upgrades; existing purchased tiers remain. Restart the game to apply changes. Both Tag players must use matching options.

### How to buy
1. Install the ZIP using the game's Mods menu, trust the code, enable and restart. Both Tag players need the same version enabled and in the same mod order.
2. Open Shop upgrades while in a shop. Hover the info button or click it to expand the details for each upgrade. Add desired tiers to the existing cart.
3. Click Checkout cart when an upgrade is selected by either player, or use the regular Buy button. Tag uses the normal native shared-cart approval and both players must press Buy. All selected cart items use the same checkout.
4. Purchased tiers are displayed in the popup; new slots are shown in the regular shelves.

Reopening a saved shop that predates the mod adds missing eligible upgrade offers without spending coins, rolling stock, moving items or changing the cart. A sold upgrade is not offered again until the next stock. No real-money currency is involved. Upgrades do not override fixed-deck shopping restrictions, the no-relic challenge or LP-payment curses. Already purchased slots persist for the run subject to the applicable native shop restrictions. Cards, relics, decks and saved replay formats are not changed.

### Source and tests
- Python wraps the native mod-item purchase and Tag shared-state sync/view only after checking their interfaces. Normal coin debit, cart approvals, sold flags, save and checkpoint are native.
- JavaScript builds a small popup and uses native shop cart handlers. No direct guest network requests or alternate purchase endpoints.
- Run tests with `python tests/test_upgrades.py` and `node tests/test_ui.mjs`. With Chromium or Edge available, `node tests/test_shop_browser.cjs` checks the popup and cart interaction; the reservation browser regression checks native solo and Tag lock controls. Previously tested with Relic Atlas, Tag Teamwork, Tag First Vote and Tag Packet Compact. The v1.2.8 pricing and Pawn Shop changes were tested against native 0.2.74 Solo and Tag campaign modules in disposable fixtures, not the live relay. No game files or real saves were modified.
- Run `./build.ps1` to build an installable ZIP. Only the manifest, README and runtime code are packaged. Tests and build files are not shipped.

In the Mods menu, **Copy GitHub link** copies this mod’s latest GitHub release URL. If the clipboard is unavailable, select and copy the displayed link manually.

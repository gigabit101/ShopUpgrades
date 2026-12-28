"""Persistent shop upgrades, purchased through native shop rows and shared Tag carts."""
from copy import deepcopy
from functools import wraps
from inspect import signature

LEVELS = "shop_upgrades_levels"
PREFIX = "shop_upgrades_"
BONUS = "shop_upgrade_bonus"
UI = "shopUpgradesUI"
TRACKS = {
    "relic": ("Relic Shelf", 1, (100, 200, 350), "Each tier adds one relic slot."),
    "single": ("Card Display", 2, (60, 120, 200), "Each tier adds two single-card slots."),
    "pack": ("Booster Rack", 1, (80, 160, 260), "Each tier adds one booster-pack slot."),
}
INSTALLED = False


def levels(run):
    stored = run.get(LEVELS)
    if not isinstance(stored, dict):
        stored = {}
    return {k: max(0, min(3, stored.get(k, 0))) if type(stored.get(k, 0)) is int else 0
            for k in TRACKS}


def offer_id(track, rank):
    return f"{PREFIX}{track}_{rank}"


def parse_offer(item):
    if not isinstance(item, dict) or item.get("kind") != "mod":
        return None
    key = item.get("id", "")
    if not isinstance(key, str) or not key.startswith(PREFIX):
        return None
    for track in TRACKS:
        for rank in range(1, 4):
            if key == offer_id(track, rank):
                return track, rank
    return None


def ordinary_player(run):
    import content
    character = content.CHARACTERS[run.get("character", 0)]
    return not (character.get("copycat") or character.get("engine_deck"))


def can_offer(run, track):
    import payment
    return (ordinary_player(run) and not payment.in_lp(run)
            and not (track == "relic" and run.get("challenge_level") == -1))


def offer(track, rank):
    name, slots, prices, description = TRACKS[track]
    return dict(kind="mod", id=offer_id(track, rank), name=f"{name} {rank}/3",
                text=description + " Permanent for this run.", price=prices[rank-1],
                sold=False, upgrade_track=track, upgrade_rank=rank)


def price(run, kind, base):
    import campaign as g
    import approved_relics as ar
    import mod_shop_items
    discount = max(0, 1 - g.amount(run, "discount") / 100)
    v = ar.price(run, kind, max(1, round(base * discount)))
    return max(1, round(v * mod_shop_items.price_factor(kind)))


def relic_rows(run, items, count, rng):
    import campaign as g
    import archetype_relics as ar
    if run.get("challenge_level") == -1:
        return []
    stocked = {it.get("id") for it in items if it.get("kind") == "artifact"}
    options = [k for k in g.shop_relic_pool(run) if k not in stocked]
    if not options:
        return []
    prices = {k: price(run, "artifact", g.ARTIFACTS[k][1]) for k in options}
    chosen = ar.shop_sample(options, min(count, len(options)), run, rng, prices=prices,
                            weighted_taken=len(stocked))
    return [dict(kind="artifact", id=k, price=prices[k], sold=False, **{BONUS:"relic"})
            for k in chosen]


def single_rows(run, items, count, rng):
    import campaign as g
    import relic_affinity
    import archetype_relics
    import shop_rewards
    import card_rarity
    import single_prices
    import mod_hooks
    import random_cards
    import storage
    import unlocks
    from campaign_expansion import buys_cards
    if not buys_cards(run):
        return []
    random_shop = random_cards.has_pool(run)
    profile = storage.profile()
    options = (random_cards.shop_cards(run) if random_shop
               else [c for c in g.CARDS if unlocks.card_allowed(c, profile)])
    stocked = {shop_rewards.limit_key(it["id"]) for it in items if it.get("kind") == "single"}
    maxed = shop_rewards.maxed_identities(run)
    options = [c for c in options if shop_rewards.limit_key(c["id"]) not in stocked | maxed]
    if not options:
        return []
    multipliers = archetype_relics.fused_stock_boost(
        relic_affinity.card_multipliers(options, run), options, run)
    modded = mod_hooks.card_factors(options, run)
    poly = shop_rewards.polymerization_boost(run)
    def weight(c):
        cid = c["id"]
        return max(1e-9, card_rarity.weight(cid) * multipliers.get(cid, 1)
                   * modded.get(cid, 1) * poly.get(cid, 1))
    rows = []
    bundles = random_cards.bundle_map(run) if random_shop else {}
    for _ in range(count):
        if not options:
            break
        c = rng.choices(options, weights=[weight(c) for c in options], k=1)[0]
        cid = c["id"]
        row = dict(kind="single", id=cid, sold=False, price=price(run, "single", single_prices.single_price(cid, rng)),
                   **{BONUS:"single"})
        if len(bundles.get(cid, ())) > 1:
            row["bundle"] = list(bundles[cid])
        rows.append(row)
        identity = shop_rewards.limit_key(cid)
        options = [c for c in options if shop_rewards.limit_key(c["id"]) != identity]
    return rows


def pack_rows(run, items, count, rng):
    import content
    import approved_relics as ar
    import random_cards
    import relics_dec24
    import relic_affinity
    import shop_rewards
    import storage
    import unlocks
    import mod_shop
    import pack_prices
    from campaign_expansion import buys_cards
    if not buys_cards(run):
        return []
    current = {it["id"] for it in items if it.get("kind") == "pack"}
    profile = storage.profile()
    if random_cards.has_pool(run) or relics_dec24.random_packs_only(run):
        chosen = [random_cards.RANDOM_PACK] * count
    else:
        options = [p["id"] for p in content.PACKS
                   if (not p.get("draft_only") or ar.has(run, "duelist_catalogue"))
                   and p["id"] not in current and shop_rewards.pack_offered(p, rng)
                   and unlocks.available("pack", p["id"], profile)
                   and mod_shop.pack_for(relic_affinity.team(run), p)]
        chosen = rng.sample(options, min(count, len(options)))
    rows = []
    for pid in chosen:
        stocked = pack_prices.stock(content.PACK_BY_ID.get(pid), rng)
        stocked["price"] = price(run, "pack", stocked["price"])
        rows.append(dict(kind="pack", id=pid, **stocked, sold=False,
                         opponent_pack=False, **{BONUS:"pack"}))
    return rows


ROW_CREATORS = {"relic": relic_rows, "single": single_rows, "pack": pack_rows}


def on_shop_stocked(run, items, rng):
    if not INSTALLED:
        return
    owned = levels(run)
    # Work in a temporary list so an incompatible future stock API cannot
    # leave half the upgrade stock in an otherwise valid shop.
    extra = []
    for track, (_, slots, _, _) in TRACKS.items():
        count = owned[track] * slots - sum(it.get(BONUS) == track for it in items)
        if count > 0:
            extra.extend(ROW_CREATORS[track](run, items + extra, count, rng))
    for track, rank in owned.items():
        if rank < 3 and can_offer(run, track) and not any(parse_offer(it) and parse_offer(it)[0] == track for it in items):
            extra.append(offer(track, rank + 1))
    items.extend(extra)


def install_buy():
    import mod_shop_items
    original = getattr(mod_shop_items, "buy", None)
    if not callable(original) or tuple(signature(original).parameters) != ("run", "item", "rng"):
        return False
    if getattr(original, "_shop_upgrades", False):
        return True
    @wraps(original)
    def buy(run, item, rng):
        key = item.get("id", "") if isinstance(item, dict) else ""
        if not isinstance(key, str) or not key.startswith(PREFIX):
            return original(run, item, rng)
        parsed = parse_offer(item)
        if not parsed:
            raise ValueError("Unknown shop upgrade.")
        track, rank = parsed
        owned = levels(run)
        if (run.get("stage") != "shop" or item.get("sold") or not can_offer(run, track)
                or rank != owned[track] + 1 or item.get("price") != TRACKS[track][2][rank-1]
                or item.get("upgrade_rank") != rank or item.get("upgrade_track") != track
                or run.get("gold", 0) < item["price"]
                or not any(it is item for it in run.get("shop", []))):
            raise ValueError("That upgrade is unavailable. Refresh the shop.")
        # This path is reached from native campaign.buy BEFORE its payment
        # and save. Do not independently debit coins. Compute new offers first
        # and append only, so already selected item indices never shift.
        rows = ROW_CREATORS[track](run, run["shop"], TRACKS[track][1], rng)
        owned[track] = rank
        run[LEVELS] = owned
        run["shop"].extend(rows)
        return []
    buy._shop_upgrades = True
    mod_shop_items.buy = buy
    return True


def install_tag():
    from tag_campaign import TagCampaign
    sync, view = TagCampaign.sync, TagCampaign.view
    if tuple(signature(sync).parameters) != ("self",) or tuple(signature(view).parameters) != ("self", "seat"):
        return False
    if not getattr(sync, "_shop_upgrades", False):
        @wraps(sync)
        def shared_sync(self):
            # Native buy_carts synchronizes after each seat. Rank is monotonic,
            # so guest purchases enter shared state before the native copy.
            runs = [self.shared, *self.players]
            if any(LEVELS in run for run in runs):
                self.shared[LEVELS] = {k: max(levels(run)[k] for run in runs) for k in TRACKS}
            return sync(self)
        shared_sync._shop_upgrades = True
        TagCampaign.sync = shared_sync
    if not getattr(view, "_shop_upgrades", False):
        @wraps(view)
        def shared_view(self, seat):
            result = view(self, seat)
            if result.get("phase") == "shop" and isinstance(result.get("run"), dict):
                shopping = result.get("shopping") or {}
                result["run"][UI] = dict(seat=seat, carts=deepcopy(shopping.get("carts", [[], []])),
                                         locks=list(shopping.get("locks", [None,None])),
                                         paused=bool(result.get("paused")),
                                         choosing=bool((shopping.get("choosing") or [False,False])[seat]),
                                         revision=shopping.get("cartRev"))
            return result
        shared_view._shop_upgrades = True
        TagCampaign.view = shared_view
    return True


def on_cards_installed(game):
    global INSTALLED
    # Only offer purchases when the native transaction and shared state
    # interfaces can be installed. Unknown versions fail closed.
    INSTALLED = install_tag() and install_buy()

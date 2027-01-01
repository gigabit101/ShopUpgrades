"""Persistent shop upgrades, purchased through native shop rows and shared Tag carts."""
from copy import deepcopy
from functools import wraps
from inspect import signature

# Package import in-game; portable tests load this module as a package too.
from . import rerolls, reservation, bargains, special_stock, pawn

LEVELS = "shop_upgrades_levels"
PREFIX = "shop_upgrades_"
BONUS = "shop_upgrade_bonus"
UI = "shopUpgradesUI"
MOD_ID = "shop-upgrades"
MAX_TIERS = 5
PRICE_PERCENTS = (25, 50, 75, 100, 125, 150, 200)
PRICE_VERSION = 3
TRACKS = {
    "relic": ("Relic Shelf", 1, (25, 100, 175, 275, 400), "Each tier adds one relic slot."),
    "single": ("Card Display", 2, (15, 60, 100, 150, 225), "Each tier adds two single-card slots."),
    "pack": ("Booster Rack", 1, (20, 80, 130, 200, 300), "Each tier adds one booster-pack slot."),
    "bargain": ("Bargain Bin", 1, (20, 80, 140), "Each tier adds a discounted extra card or relic."),
    "specialist": ("Specialist Counter", 1, (28, 110, 180), "Each tier adds a deck-matched card slot."),
    "premium": ("Premium Display", 1, (35, 140, 225), "Each tier adds a higher-rarity stock slot."),
    "reservation": ("Reservation Desk", 1, (25, 100, 175), "Each tier allows one card or booster reservation."),
    "reroll": ("Reroll Pass", 10, (25, 100, 175), "Each tier reduces paid rerolls by 10%."),
    "workshop": ("Pack Workshop", 1, (35, 140, 225), "Each tier adds one card to offered booster packs."),
    "pawn": ("Pawn Shop", pawn.SALES_PER_TIER, (15, 40, 75), "Sell up to ten more spare cards per shop visit."),
}
LEGACY_PRICES = {
    "relic": (50, 200, 350, 550, 800),
    "single": (30, 120, 200, 300, 450),
    "pack": (40, 160, 260, 400, 600),
    "bargain": (40, 160, 280),
    "specialist": (55, 220, 360),
    "premium": (70, 280, 450),
    "reservation": (50, 200, 350),
    "reroll": (50, 200, 350),
    "workshop": (70, 280, 450),
    "pawn": (30, 80, 150),
}
INSTALLED = False


def settings():
    # Native Mod Manager writes options.json; manifest defaults also work when absent.
    try:
        import mod_events
        raw = mod_events.options().get(MOD_ID, {})
    except (ImportError, AttributeError, TypeError):
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    def choice(key, values, default):
        value = raw.get(key)
        return next((n for n in values if type(value) in (int, str) and str(n) == str(value)), default)
    return {"percent": choice("price_percent", PRICE_PERCENTS, 100),
            "caps": {k: choice(k + "_tiers", range(len(TRACKS[k][2]) + 1), 3) for k in TRACKS}}


def price_at(base, percent):
    return max(1, (base * percent + 50) // 100)


def upgrade_price(track, rank, percent):
    return price_at(TRACKS[track][2][rank-1], percent)


def legacy_base(item, track, rank):
    version = item.get("upgrade_price_version")
    old = LEGACY_PRICES[track][rank-1]
    if version == 2:
        return old
    if version is None and "upgrade_price_version" not in item:
        # v1.0–1.1 legacy first tier was twice the v1.2.7 price.
        return old * 2 if rank == 1 and track != "pawn" else old
    return None


def valid_upgrade_price(item, track, rank):
    price = item.get("price")
    if type(price) is not int:
        return False
    if item.get("upgrade_price_version") == PRICE_VERSION:
        return price in {upgrade_price(track, rank, p) for p in PRICE_PERCENTS}
    base = legacy_base(item, track, rank)
    return base is not None and price in {price_at(base, p) for p in PRICE_PERCENTS}


def reprice_offers(items):
    """Migrate only unlocked, unsold offers, retaining their original multiplier."""
    changed = False
    for item in items:
        parsed = parse_offer(item)
        if not parsed or item.get("sold"):
            continue
        track, rank = parsed
        if item.get("upgrade_track") != track or item.get("upgrade_rank") != rank:
            continue
        base = legacy_base(item, track, rank)
        if base is None or type(item.get("price")) is not int:
            continue
        for percent in PRICE_PERCENTS:
            if item["price"] == price_at(base, percent):
                item["price"] = upgrade_price(track, rank, percent)
                item["upgrade_price_version"] = PRICE_VERSION
                changed = True
                break
    return changed


def levels(run):
    stored = run.get(LEVELS)
    if not isinstance(stored, dict):
        stored = {}
    return {k: max(0, min(len(TRACKS[k][2]), stored.get(k, 0))) if type(stored.get(k, 0)) is int else 0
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
        for rank in range(1, len(TRACKS[track][2]) + 1):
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
            and not (track == "relic" and run.get("challenge_level") == -1)
            and not (track == "reroll" and not rerolls.INSTALLED)
            and not (track == "reservation" and not reservation.INSTALLED)
            and not (track == "workshop" and not bargains.install_workshop())
            and not (track == "pawn" and not pawn.INSTALLED))


def offer(track, rank, config=None):
    config = config or settings()
    name, slots, prices, description = TRACKS[track]
    return dict(kind="mod", id=offer_id(track, rank), name=f"{name} {rank}/{config['caps'][track]}",
                text=description + " Permanent for this run.", price=upgrade_price(track, rank, config["percent"]),
                sold=False, upgrade_track=track, upgrade_rank=rank, upgrade_price_version=PRICE_VERSION)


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


def no_rows(run, items, count, rng):
    return []


ROW_CREATORS = {"relic": relic_rows, "single": single_rows, "pack": pack_rows,
                "reservation": no_rows, "reroll": no_rows, "workshop": bargains.workshop_rows,
                "bargain": bargains.bargain_rows, "specialist": special_stock.specialist_rows, "premium": special_stock.premium_rows, "pawn": no_rows}

# Native actions are exported after cards_installed; attach only to known signatures.
def ensure_runtime():
    try:
        if not rerolls.INSTALLED:
            rerolls.install()
        reservation.ensure_runtime()
        bargains.install_workshop()
    except (ImportError, AttributeError, TypeError, ValueError):
        pass
    try:
        pawn.ensure_runtime()
    except (ImportError, AttributeError, TypeError, ValueError):
        pass


def missing_offers(run, items):
    config = settings()
    return [offer(track, rank + 1, config) for track, rank in levels(run).items()
            if rank < config["caps"][track] and can_offer(run, track)
            and not any(parsed and parsed[0] == track for parsed in map(parse_offer, items))]


def resume_offers(run, items, reprice=True):
    # Append only. No reroll, RNG, purchase, or change to existing cart indices.
    if not INSTALLED or run.get("stage") != "shop" or not isinstance(items, list):
        return False
    ensure_runtime()
    rerolls.refresh(run)
    try:
        rows = missing_offers(run, items)
        if levels(run)["workshop"]:
            bargains.apply_workshop(run, items, levels(run)["workshop"])
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return False
    changed = reprice_offers(items) if reprice else False
    items.extend(rows)
    return bool(rows) or changed


def on_shop_stocked(run, items, rng):
    if not INSTALLED:
        return
    ensure_runtime()
    rerolls.refresh(run)
    owned = levels(run)
    # Work in a temporary list so an incompatible future stock API cannot
    # leave half the upgrade stock in an otherwise valid shop.
    extra = []
    for track, (_, slots, _, _) in TRACKS.items():
        if track not in ROW_CREATORS:
            continue
        count = owned[track] * slots - sum(it.get(BONUS) == track for it in items)
        if count > 0:
            extra.extend(ROW_CREATORS[track](run, items + extra, count, rng))
    extra.extend(missing_offers(run, items + extra))
    items.extend(extra)
    if owned["workshop"]:
        bargains.apply_workshop(run, items, owned["workshop"])
    if owned["reservation"]:
        reservation.stock(run, items)


def on_shop_item_bought(run, item, rng, obtained):
    reservation.bought(run, item)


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
                or rank != owned[track] + 1
                # Already stocked offers keep their advertised price when options change.
                or not valid_upgrade_price(item, track, rank)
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
        rerolls.refresh(run)
        if owned["workshop"]:
            bargains.apply_workshop(run, run["shop"], owned["workshop"])
        if owned["reservation"]:
            reservation.annotate(run)
        return []
    buy._shop_upgrades = True
    mod_shop_items.buy = buy
    return True


def install_tag():
    from tag_campaign import TagCampaign
    sync, view, restore = TagCampaign.sync, TagCampaign.view, TagCampaign.restore
    if tuple(signature(sync).parameters) != ("self",) or tuple(signature(view).parameters) != ("self", "seat"):
        return False
    if not getattr(restore, "_shop_upgrades", False):
        if tuple(signature(restore).parameters) != ("data",):
            return False
        @wraps(restore)
        def shared_restore(cls, data):
            self = restore(data)
            # Preserve prices if either player already has a cart or lock.
            unlocked = not any(self.shopping.get("carts", ())) and not any(self.shopping.get("locks", ()))
            if self.phase == "shop" and resume_offers(self.players[0], self.shared.get("shop"), reprice=unlocked):
                self.sync()
            return self
        shared_restore._shop_upgrades = True
        TagCampaign.restore = classmethod(shared_restore)
    if not getattr(sync, "_shop_upgrades", False):
        @wraps(sync)
        def shared_sync(self):
            # Native buy_carts synchronizes after each seat. Rank is monotonic,
            # so guest purchases enter shared state before the native copy.
            runs = [self.shared, *self.players]
            if any(LEVELS in run for run in runs):
                self.shared[LEVELS] = {k: max(levels(run)[k] for run in runs) for k in TRACKS}
            result = sync(self)
            ensure_runtime()
            if rerolls.INSTALLED:
                rerolls.refresh(self.shared)
                for player in self.players:
                    rerolls.refresh(player)
            return result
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
                                         revision=shopping.get("cartRev"), config=settings())
            return result
        shared_view._shop_upgrades = True
        TagCampaign.view = shared_view
    return True


def install_solo_resume():
    import shop_rewards
    original = getattr(shop_rewards, "normalize_run", None)
    if not callable(original) or tuple(signature(original).parameters) != ("run",):
        return False
    if getattr(original, "_shop_upgrades", False):
        return True
    @wraps(original)
    def normalize(run):
        result = original(run)
        if run.get("history_mode") != "tag" and "tag_seat" not in run:
            resume_offers(run, run.get("shop"))
        return result
    normalize._shop_upgrades = True
    shop_rewards.normalize_run = normalize
    return True


def on_cards_installed(game):
    global INSTALLED
    # Only offer purchases when the native transaction and shared state
    # interfaces can be installed. Unknown versions fail closed.
    INSTALLED = install_tag() and install_buy() and install_solo_resume()
    if INSTALLED:
        reservation.install()
        pawn.install()

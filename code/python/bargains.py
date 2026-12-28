"""Bargain Bin and Pack Workshop. All purchases still flow through native campaign transactions."""
from functools import wraps
from inspect import signature, unwrap

BARGAIN_DISCOUNT = 30
WORKSHOP_MAX = 3
PACK_BONUS = "shop_upgrade_pack_bonus"
PACK_SIZE = "shop_upgrade_pack_size"


def bargain_rows(run, items, count, rng):
    """One discounted native single/relic per level; use the other kind if the picked pool is empty."""
    from .hooks import single_rows, relic_rows, BONUS

    rows = []
    for _ in range(max(0, count)):
        creators = [single_rows, relic_rows]
        if rng.randrange(2):
            creators.reverse()
        for creator in creators:
            stock = creator(run, items + rows, 1, rng)
            if not stock:
                continue
            row = stock[0]
            row["price"] = max(1, (row["price"] * (100 - BARGAIN_DISCOUNT) + 50) // 100)
            row[BONUS] = "bargain"
            rows.append(row)
            break
    return rows


def workshop_rows(run, items, count, rng):
    """This track changes pack contents, not the number of product rows."""
    return []


def _pack_and_pools(game, item):
    """Only ordinary offered boosters; preserve random seeds and authored slot layouts."""
    import content
    import storage
    import unlocks

    pack = content.PACK_BY_ID.get(item.get("id"))
    if not pack or pack.get("slots"):
        return None
    try:
        base_size = int(pack.get("cards_per_pack") or 9)
    except (TypeError, ValueError):
        return None
    if not 1 <= base_size <= 100:
        return None
    profile = storage.profile()

    def allowed(cid):
        return cid in game.BY_ID and unlocks.card_allowed(game.BY_ID[cid], profile)

    common = [cid for cid in pack.get("common", ()) if allowed(cid)]
    rare = [cid for cid in pack.get("rare", ()) if allowed(cid)]
    starters = [] if pack.get("draft_only") else [
        cid for cid in pack.get("starter_support", ()) if allowed(cid) and game.normal_starter(cid)
    ]
    return pack, base_size, common, common + rare + starters


def _identity_pool(game, pool, used=()):
    """Retain one physical print identity per eligible candidate, as the native booster does."""
    seen = set(used)
    result = []
    for cid in pool:
        key = game.print_identity(cid)
        if key not in seen:
            seen.add(key)
            result.append(cid)
    return result


def _eligible_row(item):
    return (item.get("kind") == "pack" and not item.get("opponent_pack")
            and not item.get("forced") and not item.get("forced_pack"))


def _bonus_cards(game, item, pulls, rng):
    """Native booster unchanged; append distinct eligible weighted common draws before its premium."""
    import card_rarity

    amount = item.get(PACK_BONUS)
    if type(amount) is not int or not 1 <= amount <= WORKSHOP_MAX or not _eligible_row(item):
        return pulls
    spec = _pack_and_pools(game, item)
    if spec is None or not pulls:
        return pulls
    pack, _, common, all_cards = spec
    used = {game.print_identity(cid) for cid in pulls}
    extra = []
    for _ in range(amount):
        candidates = _identity_pool(game, common, used) or _identity_pool(game, all_cards, used)
        if not candidates:
            break
        cid = card_rarity.choose(candidates, rng, pack.get("rarity_weights"))
        used.add(game.print_identity(cid))
        extra.append(cid)
    if not extra:
        return pulls
    return list(pulls[:-1]) + extra + list(pulls[-1:])


def _closure_cell(fn, name):
    native = unwrap(fn)
    closure = getattr(native, "__closure__", None) or ()
    names = getattr(getattr(native, "__code__", None), "co_freevars", ())
    return dict(zip(names, closure)).get(name)


def install_workshop(game=None):
    """The installed 0.2.69 native buy and X-Ray share one inner opener.
    Wrap only that exact cell, leaving native validation, payment, misprints, Tag carts,
    save and the already-rolled X-Ray contents untouched. Never patch generic open_pack.
    """
    if game is None:
        import campaign as game
    buy = getattr(game, "buy", None)
    xray = getattr(game, "xray_pack", None)
    if not callable(buy) or not callable(xray):
        return False
    try:
        if tuple(signature(unwrap(buy)).parameters) != ("run", "index", "rng"):
            return False
        if tuple(signature(unwrap(xray)).parameters) != ("run", "index", "rng"):
            return False
        cell = _closure_cell(buy, "open_shop_pack")
        if cell is None or _closure_cell(xray, "open_shop_pack") is not cell:
            return False
        original = cell.cell_contents
        if not callable(original) or tuple(signature(original).parameters) != ("run", "item", "rng"):
            return False
        if getattr(original, "_shop_upgrades_workshop", False):
            return True
        if getattr(unwrap(original), "__name__", None) != "open_shop_pack":
            return False
    except (AttributeError, TypeError, ValueError):
        return False

    @wraps(original)
    def open_shop_pack(run, item, rng):
        pulls = original(run, item, rng)
        return _bonus_cards(game, item, pulls, rng)

    open_shop_pack._shop_upgrades_workshop = True
    cell.cell_contents = open_shop_pack
    return True


def apply_workshop(run, items, tier):
    """Mark unsold, unviewed, unreserved ordinary packs at stock or a paid Workshop upgrade.
    Existing rows keep positions. Existing bonuses never shrink. A reserved pack's advertised
    size is frozen, and X-Ray previews stay byte-for-byte unchanged.
    """
    import campaign as game

    if not install_workshop(game) or type(tier) is not int or not 1 <= tier <= WORKSHOP_MAX:
        return False
    changed = False
    for item in items:
        if (not isinstance(item, dict) or not _eligible_row(item) or item.get("sold")
                or item.get("xray") or item.get("shop_reserved") is True):
            continue
        spec = _pack_and_pools(game, item)
        if spec is None:
            continue
        _, base_size, _, all_cards = spec
        bonus = min(tier, max(0, len(_identity_pool(game, all_cards)) - base_size))
        current = item.get(PACK_BONUS, 0)
        if type(current) is not int:
            current = 0
        if bonus <= current:
            continue
        item[PACK_BONUS] = bonus
        item[PACK_SIZE] = base_size + bonus
        changed = True
    return changed

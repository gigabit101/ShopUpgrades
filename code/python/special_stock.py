"""Strict themed and premium bonus stock for Shop Upgrades.

Rows use ordinary native purchase types and prices. No player inventory, money,
relic ownership, deck selections, or existing shop positions are changed here.
"""
from collections import Counter
from math import isfinite

BONUS = "shop_upgrade_bonus"
SPECIALIST_SEAT = "shop_upgrade_specialist_seat"
SETCODE_ARCHETYPE_BITS = 0xFFF
# Native 0.2.69 curated core categories and the corresponding EDOPro families.
# Generic type/attribute/material categories are deliberately absent.
_NATIVE_CORE_FAMILIES = {
    "amazoness": 0x04, "ojama": 0x0F, "darkscorpion": 0x1A,
    "gravekeeper": 0x2E, "archfiend": 0x45, "toon": 0x62,
    "harpie": 0x64, "darkmagician": 0xA2, "chaos": 0xCF,
    "blueeyes": 0xDD, "exodia": 0xDE,
}


def _price(run, kind, base):
    # The game imports this module as mods.<package>.special_stock.
    # Defer importing hooks because it owns ROW_CREATORS and imports us.
    from .hooks import price
    return price(run, kind, base)


def _codes(card, wanted=None):
    """Native archetype family codes (upper four bits denote sub-archetypes)."""
    codes = set()
    for raw in card.get("data", {}).get("setcodes", ()):
        try:
            code = int(raw) & SETCODE_ARCHETYPE_BITS
        except (TypeError, ValueError):
            continue
        if code and (wanted is None or code in wanted):
            codes.add(code)
    # The real game card list has legacy records without any setcode, e.g.
    # 74677422 Red-Eyes Black Dragon. Honor native exact core/support rules,
    # but do not infer families from randomized cards' borrowed names.
    import shop_rewards
    if not shop_rewards.is_randomized(card):
        for key, code in _NATIVE_CORE_FAMILIES.items():
            if (wanted is None or code in wanted) and code not in codes and shop_rewards.is_core(card, key):
                codes.add(code)
        # The stock game groups Red-Eyes with Blue-Eyes in twin_eyes. Split
        # them here using its own named/quoted support matching convention.
        archetype = "Red-Eyes"
        if (wanted is None or 0x3B in wanted) and (archetype in card.get("name", "") or f'"{archetype}' in (card.get("desc") or "")):
            codes.add(0x3B)
    return codes


def _selected_codes(member):
    """Use selected Main/Extra Deck cards only, not every owned/carded Yes mark."""
    import campaign as g
    counts = Counter()
    pool = member.get("pool", ())
    for index in member.get("selected", ()):
        if type(index) is int and 0 <= index < len(pool):
            card = g.BY_ID.get(pool[index])
            if card:
                counts.update(_codes(card))
    # A single incidental tech card is not a deck theme. Keep archetypes with
    # at least two selected copies and at least half the strongest family;
    # genuine hybrid decks can still have multiple qualifying families.
    strongest = max(counts.values(), default=0)
    threshold = max(2, (strongest + 1) // 2)
    return Counter({code: count for code, count in counts.items() if count >= threshold})


def _team(run):
    import relic_affinity as affinity
    return sorted(affinity.team(run), key=lambda member: member.get("tag_seat", 0))


def _bundle(cid, bundles):
    return list(bundles.get(cid) or (cid,))


def _stocked_identities(items):
    import shop_rewards
    return {
        shop_rewards.limit_key(cid)
        for it in items
        if it.get("kind") == "single" and "id" in it
        for cid in [it["id"], *(it.get("bundle") or ())]
    }


def _fits_bundle(member, cid, bundles, owned_counts):
    """A whole randomized bundle must be legal for at least its intended seat."""
    import approved_relics as ar
    import shop_rewards
    cards = _bundle(cid, bundles)
    additions = Counter(shop_rewards.limit_key(c) for c in cards)
    for c in cards:
        identity = shop_rewards.limit_key(c)
        limit = ar.card_limit(member, c)
        if limit is not None and owned_counts[identity] + additions[identity] > limit:
            return False
    return True


def _candidate_cards(run, items, team, eligible=None):
    import campaign as g
    import random_cards
    import shop_rewards
    import storage
    import unlocks
    from campaign_expansion import buys_cards
    if not buys_cards(run):
        return [], {}, {}
    profile = storage.profile()
    randomized = random_cards.has_pool(run)
    options = (random_cards.shop_cards(run) if randomized
               else [card for card in g.CARDS if unlocks.card_allowed(card, profile)])
    bundles = random_cards.bundle_map(run) if randomized else {}
    stocked = _stocked_identities(items)
    maxed = shop_rewards.maxed_identities(run)
    ownership = [Counter(shop_rewards.limit_key(cid) for cid in member.get("pool", ()))
                 for member in team]
    cards = []
    legal_for = {}
    for card in options:
        # Theme/rarity filtering cannot affect eligibility for another card.
        # Do it before the expensive native per-seat copy-limit queries.
        if eligible is not None and not eligible(card):
            continue
        cid = card["id"]
        keys = {shop_rewards.limit_key(c) for c in _bundle(cid, bundles)}
        if shop_rewards.limit_key(cid) in maxed or keys & stocked:
            continue
        seats = {i for i, member in enumerate(team)
                 if _fits_bundle(member, cid, bundles, ownership[i])}
        if seats:
            cards.append(card)
            legal_for[cid] = seats
    return cards, bundles, legal_for


def _card_weights(run, cards):
    import card_rarity
    import relic_affinity
    import archetype_relics
    import mod_hooks
    import shop_rewards
    if not cards:
        return {}
    multipliers = archetype_relics.fused_stock_boost(
        relic_affinity.card_multipliers(cards, run), cards, run)
    modded = mod_hooks.card_factors(cards, run)
    poly = shop_rewards.polymerization_boost(run)
    weights = {}
    for card in cards:
        cid = card["id"]
        w = (card_rarity.weight(cid) * multipliers.get(cid, 1)
             * modded.get(cid, 1) * poly.get(cid, 1))
        if isfinite(w) and w > 0:
            weights[cid] = w
    return weights


def _choose_card(options, weights, rng, affinity=None):
    if not options:
        return None
    affinity = affinity or {}
    weights = {c["id"]: weights.get(c["id"], 0) * affinity.get(c["id"], 1)
               for c in options}
    options = [c for c in options if isfinite(weights[c["id"]]) and weights[c["id"]] > 0]
    if not options:
        return None
    return rng.choices(options, weights=[weights[c["id"]] for c in options], k=1)[0]


def _row(run, card, bundles, rng, bonus):
    import single_prices
    import shop_rewards
    cid = card["id"]
    row = dict(kind="single", id=cid, sold=False,
               price=_price(run, "single", single_prices.single_price(cid, rng)),
               **{BONUS: bonus})
    if len(bundles.get(cid, ())) > 1:
        row["bundle"] = _bundle(cid, bundles)
    return row


def _without_identity(options, chosen, bundles):
    import shop_rewards
    keys = {shop_rewards.limit_key(c) for c in _bundle(chosen["id"], bundles)}
    return [card for card in options
            if not keys & {shop_rewards.limit_key(c) for c in _bundle(card["id"], bundles)}]


def specialist_rows(run, items, count, rng):
    """One additional actual archetype single per tier, alternating Tag seats."""
    if type(count) is not int or count <= 0:
        return []
    team = _team(run)
    if not team:
        return []
    themes = [_selected_codes(member) for member in team]
    if not any(themes):
        return []
    wanted = set().union(*themes)
    options, bundles, legal_for = _candidate_cards(
        run, items, team, eligible=lambda c: bool(_codes(c, wanted)))
    codes = {card["id"]: _codes(card, wanted) for card in options}
    affinity = [{card["id"]: sum(theme[code] for code in codes[card["id"]])
                 for card in options if seat in legal_for[card["id"]]}
                for seat, theme in enumerate(themes)]
    options = [card for card in options if any(a.get(card["id"], 0) > 0 for a in affinity)]
    weights = _card_weights(run, options)
    # Alternate within a stock, including immediately-purchased tiers. For one
    # slot, rotate the first seat on later encounters and paid/free rerolls.
    present = sum(it.get(BONUS) == "specialist" for it in items)
    prior = [it.get(SPECIALIST_SEAT) for it in items if it.get(BONUS) == "specialist"]
    turn = sum(int(run.get(key, 0) or 0) for key in ("round", "loop", "shop_visit_rerolls"))
    turn += present
    if not prior:
        # Native reroll increments shop_visit_rerolls after stock generation.
        # The previous shop is still attached to run here, so alternate against
        # the last real bonus row rather than relying on a not-yet-updated counter.
        prior = [it.get(SPECIALIST_SEAT) for it in (run.get("shop") or ())
                 if it.get(BONUS) == "specialist"]
    if len(team) > 1 and prior and prior[-1] in (0, 1):
        turn = 1 - prior[-1]
    rows = []
    for _ in range(count):
        row = None
        for offset in range(len(team)):
            seat = (turn + offset) % len(team)
            candidates = [card for card in options if affinity[seat].get(card["id"], 0) > 0]
            chosen = _choose_card(candidates, weights, rng, affinity[seat])
            if chosen is None:
                continue
            row = _row(run, chosen, bundles, rng, "specialist")
            row[SPECIALIST_SEAT] = seat
            options = _without_identity(options, chosen, bundles)
            turn = seat + 1
            break
        if row is None:
            break
        rows.append(row)
    return rows


def _ultra(card):
    """Same native higher-rarity rule as Prospector Lens/shop's Ultra finish."""
    import card_rarity
    return (card["id"] in card_rarity.ULTRA
            or any(str(p.get("rarity", "")) == "Ultra Rare" for p in card.get("sets", ())))


def _rare_relics(run, items):
    import campaign as g
    import archetype_relics as ar
    if run.get("challenge_level") == -1:
        return []
    stocked = {it.get("id") for it in items if it.get("kind") == "artifact"}
    return [key for key in g.shop_relic_pool(run)
            if key not in stocked and 0 < ar.RARITY.get(key, 1.0) < 1.0]


def premium_rows(run, items, count, rng):
    """Reserve one extra native Ultra card or explicitly rare relic per tier."""
    if type(count) is not int or count <= 0:
        return []
    import campaign as g
    import archetype_relics as ar
    team = _team(run)
    if not team:
        return []
    cards, bundles, _ = _candidate_cards(run, items, team, eligible=_ultra)
    cards = [card for card in cards if _ultra(card)]
    weights = _card_weights(run, cards)
    cards = [card for card in cards if card["id"] in weights]
    relics = _rare_relics(run, items)
    prices = {key: _price(run, "artifact", g.ARTIFACTS[key][1]) for key in relics}
    rows = []
    for _ in range(count):
        if not cards and not relics:
            break
        # Keep cards and relics equally represented when both pools have room,
        # regardless of how many thousands of ordinary cards exist.
        if relics and (not cards or rng.random() < 0.5):
            stock = ar.shop_sample(relics, 1, run, rng, prices=prices,
                                   weighted_taken=sum(it.get("kind") == "artifact" for it in items + rows))
            chosen = next((key for key in stock if key in relics), None)
            if chosen is not None:
                rows.append(dict(kind="artifact", id=chosen, sold=False, price=prices[chosen], **{BONUS: "premium"}))
                relics.remove(chosen)
                continue
            relics = []
        chosen = _choose_card(cards, weights, rng)
        if chosen is None:
            break
        rows.append(_row(run, chosen, bundles, rng, "premium"))
        cards = _without_identity(cards, chosen, bundles)
    return rows

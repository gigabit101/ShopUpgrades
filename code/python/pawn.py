"""Pawn Shop: native-authoritative selling of unselected, unprotected pool copies."""
from collections import Counter
from copy import deepcopy
from functools import wraps
from hashlib import sha256
from inspect import signature
import json
import sys

COUNTER = "shop_pawn_sales"
UI = "shopPawnUI"
LEVELS = "shop_upgrades_levels"
BOUND = 1 << 50
SLOTS = 1 << 16
NONCES = 1 << 34
BASE_SALES = 10
SALES_PER_TIER = 10
MAX_TIERS = 3
INSTALLED = False
SOLO_VIEW = False


def capacity(run):
    values = run.get(LEVELS)
    level = values.get("pawn", 0) if isinstance(values, dict) else 0
    paid = min(MAX_TIERS, max(0, level)) if type(level) is int else 0
    # Keep the existing explicit Disabled option. Already purchased tiers
    # remain active if the option is lowered or disabled during a run.
    try:
        import mod_events
        raw = mod_events.options().get("shop-upgrades", {})
        disabled = isinstance(raw, dict) and str(raw.get("pawn_tiers")) == "0"
    except (ImportError, AttributeError, TypeError):
        disabled = False
    return BASE_SALES + SALES_PER_TIER * paid if paid or not disabled else 0


def visit(run):
    return [run.get("loop", 0), run.get("round", 0)]


def used(run):
    row = run.get(COUNTER)
    if not isinstance(row, dict) or row.get("visit") != visit(run):
        return 0
    n = row.get("count")
    return max(0, min(BASE_SALES + SALES_PER_TIER * MAX_TIERS, n)) if type(n) is int else 0


def remaining(run):
    return max(0, capacity(run) - used(run))


def eligible_state(run):
    import content
    import payment
    return (run.get("stage") == "shop" and capacity(run) > 0
            and not content.fixed_deck(run) and not payment.in_lp(run))


def protected(run):
    """Protect deck copies, signatures, golden cards, misprints and all positively marked card IDs."""
    pool = run.get("pool") or []
    protect = set(run.get("selected") or [])
    for slot in run.get("deck_slots") or []:
        for pair in slot or []:
            if isinstance(pair, (list, tuple)) and len(pair) == 2 and type(pair[0]) is int:
                if 0 <= pair[0] < len(pool) and pool[pair[0]] == pair[1]:
                    protect.add(pair[0])
    for key in (run.get("card_mods") or {}):
        try:
            protect.add(int(key))
        except (ValueError, TypeError):
            pass
    guaranteed = Counter(run.get("guaranteed") or [])
    golden = set(run.get("golden_cards") or [])
    if run.get("golden_card") is not None: golden.add(run["golden_card"])
    faulty = run.get("faulty") or {}
    # Native star/Marked Yes is +1, cross/Marked No is -1. Marks belong
    # to this player's character/run and cover every copy of a card ID.
    marks = run.get("card_marks") or {}
    if not isinstance(marks, dict):
        raise ValueError("Invalid card marks; reopen the Pawn Shop.")
    for index, cid in enumerate(pool):
        if guaranteed[cid] > 0:
            protect.add(index)
            guaranteed[cid] -= 1
        if cid in golden or str(cid) in faulty or marks.get(str(cid), marks.get(cid)) in (1, "1"):
            protect.add(index)
    return protect


def payout(card):
    import card_rarity
    return 5 if card["id"] in card_rarity.ULTRA or any(
        row.get("rarity") == "Ultra Rare" for row in card.get("sets") or []
    ) else 3


def quotes(run):
    """One ASCII digit per physical pool slot; small even in long Tag runs."""
    import campaign
    import content
    pool = run.get("pool") or []
    if not eligible_state(run) or len(pool) >= SLOTS:
        return ""
    blocked = protected(run)
    room = content.MAX_COINS - int(run.get("gold", 0))
    values = []
    for i, cid in enumerate(pool):
        card = campaign.BY_ID.get(cid)
        if i in blocked or not card:
            values.append("0")
            continue
        price = payout(card)
        values.append(str(price) if price <= room else "0")
    return "".join(values)


def nonce(run, codes):
    """Stale click fails if collection, price/protected status, visit or shared allowance changed."""
    data = [run.get("started_at"), run.get("tag_seat"), visit(run), used(run), capacity(run),
            run.get("pool"), run.get("selected"), run.get("deck_slots"),
            run.get("card_mods"), run.get("faulty"), run.get("guaranteed"),
            run.get("golden_card"), run.get("golden_cards"), run.get("card_marks"), codes]
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return int.from_bytes(sha256(raw.encode()).digest()[:5], "big") % NONCES


def is_token(value):
    return type(value) is int and -2 * BOUND < value <= -BOUND


def token_for(run, codes, index):
    return -BOUND - nonce(run, codes) * SLOTS - index


def view(run, blocked=False):
    if not INSTALLED or not isinstance(run, dict) or not capacity(run) or run.get("stage") != "shop":
        return None
    try:
        import content
        ready = eligible_state(run) and not blocked and remaining(run) > 0
        codes = quotes(run) if ready else ""
        return {"remaining": remaining(run), "cap": capacity(run), "ready": bool(ready),
                "codes": codes, "nonce": nonce(run, codes) if ready else 0,
                "walletRoom": max(0, content.MAX_COINS - int(run.get("gold", 0)))}
    except (AttributeError, KeyError, ValueError, TypeError, IndexError):
        return {"remaining": remaining(run), "cap": capacity(run), "ready": False, "codes": "", "nonce": 0}


def removed_copy(run, i):
    """Remap the same pool-index fields as native Tag trade, and preserve saved deck slots."""
    pool = run["pool"]
    keep = [j for j in range(len(pool)) if j != i]
    remap = {old: new for new, old in enumerate(keep)}
    # Selected/saved and modified copies are excluded before mutation. Validate
    # the fields first: unexpected save formats must not lose deck references.
    selected = run.get("selected") or []
    if any(type(j) is not int or j not in remap for j in selected):
        raise ValueError("Your deck changed. Reopen the Pawn Shop.")
    mods = run.get("card_mods") or {}
    if not isinstance(mods, dict) or any(not str(k).isdigit() or int(k) not in remap for k in mods):
        raise ValueError("Your modified cards changed. Reopen the Pawn Shop.")
    changes = {"pool": [pool[j] for j in keep], "selected": [remap[j] for j in selected],
               "card_mods": {str(remap[int(k)]): deepcopy(v) for k, v in mods.items()}}
    if "new_cards_from" in run:
        boundary = run["new_cards_from"]
        if type(boundary) is not int or not 0 <= boundary <= len(pool):
            raise ValueError("Invalid collection boundary.")
        changes["new_cards_from"] = boundary - int(i < boundary)
    if "deck_slots" in run:
        slots = []
        for slot in run["deck_slots"] or []:
            if slot is None:
                slots.append(None)
                continue
            converted = []
            for pair in slot:
                if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                        or type(pair[0]) is not int or pair[0] not in remap
                        or pool[pair[0]] != pair[1]):
                    raise ValueError("A saved deck has missing references. Repair it before selling cards.")
                converted.append([remap[pair[0]], pair[1]])
            slots.append(converted)
        changes["deck_slots"] = slots
    if "last_misprints" in run:
        changes["last_misprints"] = []
    return changes


def sell(run, value):
    import content
    import cursed_relics
    if not INSTALLED or not eligible_state(run) or not remaining(run) or not is_token(value):
        raise ValueError("Pawn Shop is unavailable or the visit's allowance is used.")
    cursed_relics.require_choice(run)
    codes = quotes(run)
    if not codes:
        raise ValueError("No eligible cards to sell.")
    index = (-BOUND-value) % SLOTS
    if index >= len(codes) or codes[index] not in ("3", "5") or token_for(run,codes,index) != value:
        raise ValueError("Your collection changed. Choose the card again.")
    coin = int(codes[index])
    gold = int(run.get("gold", 0))
    if gold + coin > content.MAX_COINS:
        raise ValueError("Your coin wallet is full.")
    cid = run["pool"][index]
    changes = removed_copy(run,index)
    stats = deepcopy(run.get("stats") or {})
    stats["coins_earned"] = int(stats.get("coins_earned",0)) + coin
    count = used(run)+1
    changes.update(gold=gold+coin, stats=stats, **{COUNTER:{"visit":visit(run),"count":count}})
    run.update(changes)
    return {"card":cid,"coins":coin,"gold":gold+coin,"remaining":remaining(run)}


def blocked_tag(session, seat):
    return (session.phase != "shop" or session.paused or session.choice_waiting(seat)
            or any(session.shopping.get("locks", ())) or session.trade.get("status") != "idle")


def ensure_runtime():
    global INSTALLED, SOLO_VIEW
    import campaign
    from tag_campaign import TagCampaign
    # A late compatibility wrapper may hide our flags while still delegating
    # to the old methods. Rebind exactly once to the current entry points.
    if (not getattr(TagCampaign.apply, "_shop_pawn", False)
            or not getattr(TagCampaign.view, "_shop_pawn", False)):
        if not install():
            INSTALLED = False
            return False
    action = getattr(campaign, "lock_relic", None)
    if not callable(action) or tuple(signature(action).parameters) != ("run","index"):
        INSTALLED = False
        return False
    if not getattr(action,"_shop_pawn",False):
        @wraps(action)
        def lock_relic(run,index):
            return sell(run,index) if is_token(index) else action(run,index)
        lock_relic._shop_pawn = True
        campaign.lock_relic = lock_relic
    INSTALLED = bool(getattr(TagCampaign.apply,"_shop_pawn",False))
    backend = sys.modules.get("mobile_backend")
    base = getattr(backend,"state",None)
    if callable(base) and not tuple(signature(base).parameters):
        if not getattr(base,"_shop_pawn",False):
            @wraps(base)
            def state():
                result = base()
                own = result.get("run")
                payload = view(own)
                if payload is not None:
                    result["run"] = {**own,UI:payload}
                return result
            state._shop_pawn = True
            backend.state = state
        # Native solo deck editor actions can return a partial state, without
        # invoking state(). Refresh the sale quote alongside that same run patch.
        dispatch = getattr(backend, "dispatch", None)
        if (callable(dispatch) and tuple(signature(dispatch).parameters) == ("raw",)
                and not getattr(dispatch, "_shop_pawn", False)):
            @wraps(dispatch)
            def patched_dispatch(raw):
                answer = dispatch(raw)
                try:
                    request = json.loads(raw)
                    if request.get("action") not in ("toggle","auto","deselect-all","deck-load","deck-slots","mark"):
                        return answer
                    result = json.loads(answer)
                    payload = view(getattr(backend, "run", None))
                    if result.get("partial") and payload is not None:
                        patch = result.setdefault("runPatch", {})
                        if isinstance(patch, dict):
                            patch[UI] = payload
                            return json.dumps(result, ensure_ascii=False)
                except (AttributeError, ValueError, TypeError):
                    pass
                return answer
            patched_dispatch._shop_pawn = True
            backend.dispatch = patched_dispatch
        SOLO_VIEW = True
    return INSTALLED


def install():
    from tag_campaign import TagCampaign
    apply, old_view = TagCampaign.apply, TagCampaign.view
    if tuple(signature(apply).parameters) != ("self","seat","action","value") or tuple(signature(old_view).parameters) != ("self","seat"):
        return False
    if not getattr(apply,"_shop_pawn",False):
        @wraps(apply)
        def shared_apply(self,seat,action,value):
            if action != "relic-lock" or not is_token(value):
                return apply(self,seat,action,value)
            self.require_shop(self.players[seat])
            if blocked_tag(self,seat):
                raise ValueError("Finish the current trade, choice or checkout first.")
            with self.scope(seat):
                result = sell(self.players[seat],value)
            self.shared["gold"] = self.players[seat]["gold"]
            self.shared[COUNTER] = deepcopy(self.players[seat][COUNTER])
            self.sync()
            return result
        shared_apply._shop_pawn = True
        TagCampaign.apply = shared_apply
    if not getattr(old_view,"_shop_pawn",False):
        @wraps(old_view)
        def shared_view(self,seat):
            result = old_view(self,seat)
            if self.phase == "shop" and capacity(self.players[seat]):
                # Random cards/eligibility are resolved in the active seat's native context.
                with self.scope(seat):
                    payload = view(self.players[seat],blocked_tag(self,seat))
                if payload is not None:
                    result["run"][UI] = payload
            return result
        shared_view._shop_pawn = True
        TagCampaign.view = shared_view
    return True

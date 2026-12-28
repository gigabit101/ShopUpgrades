"""Reservation Desk: authoritative stock-row locks using native shop command transport."""
from copy import deepcopy
from functools import wraps
from inspect import signature
import uuid

TOKEN = "shop_reservation_token"
LOCK = "shop_reserved"
SAVED = "shop_reservation_rows"
LEVELS = "shop_upgrades_levels"
MAX = 3
BOUND = 1 << 51
INSTALLED = False


def capacity(run):
    values = run.get(LEVELS)
    n = values.get("reservation", 0) if isinstance(values, dict) else 0
    return min(MAX, max(0, n)) if type(n) is int else 0


def is_token(value):
    return type(value) is int and -2*BOUND < value <= -BOUND


def eligible(row):
    return isinstance(row, dict) and row.get("kind") in ("single", "pack") and not row.get("sold") and type(row.get("id")) in (int,str)


def issue(rows):
    used = {r.get(TOKEN) for r in rows if isinstance(r, dict)}
    while True:
        token = -BOUND - (uuid.uuid4().int % BOUND)
        if token not in used:
            return token


def annotate(run, rows=None):
    """Assign opaque IDs only to native stock rows, never from client input."""
    if not INSTALLED or not capacity(run):
        return
    rows = run.get("shop", []) if rows is None else rows
    seen = set()
    for row in rows:
        if eligible(row):
            token = row.get(TOKEN)
            if not is_token(token) or token in seen:
                row[TOKEN] = issue(rows)
            seen.add(row[TOKEN])


def remember(run, rows):
    """Keep an exact snapshot for the native boss-choice path that clears stock."""
    if capacity(run):
        run[SAVED] = deepcopy([r for r in rows if eligible(r) and r.get(LOCK) is True][:capacity(run)])


def toggle(run, token):
    if not INSTALLED or run.get("stage") != "shop" or not capacity(run):
        raise ValueError("Reservation Desk is unavailable.")
    import cursed_relics
    cursed_relics.require_choice(run)
    rows = run.get("shop") or []
    matches = [r for r in rows if eligible(r) and r.get(TOKEN) == token]
    if len(matches) != 1:
        raise ValueError("That stock changed. Choose the item again.")
    row = matches[0]
    locked = row.get(LOCK) is True
    if not locked and sum(eligible(r) and r.get(LOCK) is True for r in rows) >= capacity(run):
        raise ValueError("Reservation Desk is full. Release an item first.")
    if locked:
        row.pop(LOCK, None)
    else:
        row[LOCK] = True
    # A duplicate command with a new request id must not toggle the same physical row again.
    row[TOKEN] = issue(rows)
    remember(run, rows)
    return {"locked": not locked}


def same_product(a,b):
    if a["kind"] != b["kind"]:
        return False
    if a["kind"] == "single":
        from shop_rewards import limit_key
        return limit_key(a["id"]) == limit_key(b["id"])
    return a["id"] == b["id"]


def still_eligible(run, row):
    import campaign as g, content, random_cards, unlocks, storage, approved_relics, relics_dec24, mod_shop, relic_affinity
    from campaign_expansion import buys_cards
    if not buys_cards(run):
        return False
    if row["kind"] == "single":
        ids = [row["id"], *(row.get("bundle") or [])]
        if any(cid not in g.BY_ID for cid in ids):
            return False
        from shop_rewards import maxed_identities, limit_key
        if limit_key(row['id']) in maxed_identities(run):
            return False
        if random_cards.has_pool(run):
            options = {c["id"] for c in random_cards.shop_cards(run)}
            return row["id"] in options
        return all(unlocks.card_allowed(g.BY_ID[cid], storage.profile()) for cid in ids)
    if row["id"] == random_cards.RANDOM_PACK:
        return random_cards.has_pool(run) or relics_dec24.random_packs_only(run) or random_cards.team_allowed(run)
    if random_cards.has_pool(run) or relics_dec24.random_packs_only(run):
        return False
    p = content.PACK_BY_ID.get(row['id'])
    return bool(p and unlocks.available('pack', row['id'], storage.profile()) and mod_shop.pack_for(relic_affinity.team(run), p) and (not p.get('draft_only') or approved_relics.has(run,'duelist_catalogue')))


def stock(run, items):
    """Preserve exact price/base-price/bundle/pack metadata, consume a same-kind stock slot."""
    if not ensure_runtime() or not capacity(run):
        return
    old = run.get("shop") or []
    kept = [r for r in old if eligible(r) and r.get(LOCK) is True] if any(isinstance(r,dict) and r.get("kind") in ("single","pack") for r in old) else run.get(SAVED) or []
    used = set()
    # Reserve identical randomly rolled items first; other same-kind slots can be substituted.
    for row in deepcopy(kept[:capacity(run)]):
        if not eligible(row) or not still_eligible(run,row):
            continue
        candidates = [i for i,item in enumerate(items) if i not in used and eligible(item) and item["kind"] == row["kind"]]
        if not candidates:
            continue
        same = [i for i in candidates if same_product(items[i],row)]
        if same:
            i = same[0]
        else:
            candidates = [j for j in candidates if items[j].get("shop_upgrade_bonus") in (None, row.get("shop_upgrade_bonus"))]
            if not candidates:
                continue
            # Prefer non-featured/non-guaranteed slots, and the original upgrade shelf if applicable.
            i = min(candidates,key=lambda j:(items[j].get("shop_upgrade_bonus") != row.get("shop_upgrade_bonus"), bool(items[j].get("opponent_pack")), -j))
        # Keep the new stock's shelf accounting (bonus marker); actual reserved product metadata stays exact.
        marker = items[i].get("shop_upgrade_bonus")
        if marker is None:
            row.pop("shop_upgrade_bonus", None)
        else:
            row["shop_upgrade_bonus"] = marker
        if row["kind"] == "pack":
            row['opponent_pack'] = bool(same and items[i].get('opponent_pack'))
        row[TOKEN] = issue(items)
        items[i] = row
        used.add(i)
    annotate(run,items)
    remember(run,items)


def bought(run, item):
    annotate(run)
    if item.get(LOCK) is True:
        item.pop(LOCK,None)
        remember(run,run.get("shop") or [])


def ensure_runtime():
    """Campaign defines lock_relic near the end of module installation, after cards_installed."""
    global INSTALLED
    import campaign
    from tag_campaign import TagCampaign
    # Other mods can wrap Tag commands after cards_installed without copying
    # functools.wraps metadata (e.g. Complete Collection fusion_setup).
    # Reattach our token handler to the current public command, preserving
    # delegation for every other action. Never advertise an unbound handler.
    if not getattr(TagCampaign.apply, "_reservation_desk", False) and not install():
        INSTALLED = False
        return False
    original = getattr(campaign, "lock_relic", None)
    if not callable(original) or tuple(signature(original).parameters) != ("run", "index"):
        INSTALLED = False
        return False
    if not getattr(original,"_reservation_desk",False):
        @wraps(original)
        def lock_relic(run,index):
            if is_token(index):
                return toggle(run,index)
            return original(run,index)
        lock_relic._reservation_desk = True
        campaign.lock_relic = lock_relic
    INSTALLED = bool(getattr(TagCampaign.apply,"_reservation_desk",False))
    return INSTALLED


def install():
    """Install wrappers while native Tag exists; defer campaign.lock_relic until first run load/stock."""
    from tag_campaign import TagCampaign
    import shop_rewards
    apply, sync, normalize = TagCampaign.apply, TagCampaign.sync, shop_rewards.normalize_run
    if tuple(signature(apply).parameters) != ("self","seat","action","value") or tuple(signature(sync).parameters) != ("self",) or tuple(signature(normalize).parameters) != ("run",):
        return False
    if not getattr(apply,"_reservation_desk",False):
        @wraps(apply)
        def shared_apply(self,seat,action,value):
            if action != "relic-lock" or not is_token(value):
                return apply(self,seat,action,value)
            self.require_shop(self.players[seat])
            # Native command() already validates pause, receipt, revision and rolls back failures.
            # Do not interfere with a cart already being committed.
            if self.choice_waiting(seat) or any(self.shopping["locks"]):
                raise ValueError("Finish the current choice or unlock the checkout first.")
            host=self.players[0]
            result=toggle(host,value)
            self.shared["shop"]=deepcopy(host["shop"])
            self.shared[SAVED]=deepcopy(host[SAVED])
            self.sync()
            return result
        shared_apply._reservation_desk=True
        TagCampaign.apply=shared_apply
    if not getattr(sync,"_reservation_desk",False):
        @wraps(sync)
        def shared_sync(self):
            if ensure_runtime() and capacity(self.shared):
                annotate(self.shared)
                if any(isinstance(r,dict) and r.get("kind") in ("single","pack") for r in self.shared.get("shop") or []):
                    remember(self.shared,self.shared["shop"])
            return sync(self)
        shared_sync._reservation_desk=True
        TagCampaign.sync=shared_sync
    if not getattr(normalize,"_reservation_desk",False):
        @wraps(normalize)
        def normalize_run(run):
            result=normalize(run)
            if ensure_runtime() and run.get("history_mode") != "tag" and "tag_seat" not in run:
                annotate(run)
            return result
        normalize_run._reservation_desk=True
        shop_rewards.normalize_run=normalize_run
    return True

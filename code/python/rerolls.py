"""Discount the native paid reroll without changing native payment or free reroll use."""
from contextvars import ContextVar
from functools import wraps
from inspect import signature

_context = ContextVar("shop_upgrades_reroll_run", default=None)
INSTALLED = False


def rank(run):
    from .hooks import levels
    return min(3, levels(run).get("reroll", 0))


def discount(run):
    return (100 - 10 * rank(run)) / 100


def refresh(run):
    """Expose the same combined factor the native UI uses to calculate prices."""
    if not INSTALLED:
        return
    import mod_shop_items
    factor = mod_shop_items.price_factor("reroll") * discount(run)
    if factor == 1:
        run.pop("mod_reroll_factor", None)
    else:
        run["mod_reroll_factor"] = factor


def install():
    """Campaign action exports exist only after the cards_installed hook returns."""
    global INSTALLED
    import campaign
    import mod_shop_items
    price = getattr(campaign, "reroll_price", None)
    reroll = getattr(campaign, "reroll_shop", None)
    native = getattr(mod_shop_items, "reroll_price", None)
    if not all(callable(f) for f in (price, reroll, native, mod_shop_items.price_factor)):
        return False
    if (tuple(signature(price).parameters) != ("run",)
            or tuple(signature(reroll).parameters) != ("run", "rng")
            or tuple(signature(native).parameters) != ("price",)):
        return False
    if not getattr(native, "_shop_upgrades_reroll", False):
        # The inner native campaign.reroll_shop calls its own reroll_price closure,
        # so intercept the downstream price helper under an explicit run context.
        @wraps(native)
        def adjusted(price):
            run = _context.get()
            if run is None or not rank(run):
                return native(price)
            # Use the same half-up calculation as the game UI. Never charge
            # separately; payment, affordability and free rerolls stay native.
            return max(0, int(price * mod_shop_items.price_factor("reroll") * discount(run) + 0.5))
        adjusted._shop_upgrades_reroll = True
        mod_shop_items.reroll_price = adjusted
    def scoped(original):
        @wraps(original)
        def wrapped(run, *args, **kwargs):
            token = _context.set(run)
            try:
                return original(run, *args, **kwargs)
            finally:
                _context.reset(token)
        wrapped._shop_upgrades_reroll = True
        return wrapped
    if not getattr(price, "_shop_upgrades_reroll", False):
        campaign.reroll_price = scoped(price)
    if not getattr(reroll, "_shop_upgrades_reroll", False):
        campaign.reroll_shop = scoped(reroll)
    INSTALLED = True
    return True

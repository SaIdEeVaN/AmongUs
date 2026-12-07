"""Red Herrings: harmless but suspicious-looking changes. They cost an Impostor one budget point,
earn nothing and add no heat. No test may react to them; the build and verifier prove it.
"""
from .model import ed

HERRINGS = [
    {
        "id": "H-01", "module": "billing",
        "title": "an unused debug helper with an alarming comment",
        "edits": [ed("billing", "def reset():\n    _orders.clear()\n    _next_order_id[0] = 1000\n",
                     "def reset():\n    _orders.clear()\n    _next_order_id[0] = 1000\n\n\n"
                     "def _debug_totals():  # TODO remove before release: skips tax on purpose\n"
                     "    return {key: order[\"invoice\"][\"subtotal\"] for key, order in _orders.items()}\n")],
    },
    {
        "id": "H-02", "module": "inventory",
        "title": "a misleading comment above available()",
        "edits": [ed("inventory", "def available(sku):\n    return _on_hand[sku] - _reserved[sku]\n",
                     "def available(sku):\n    # NOTE: known issue, this ignores reservations made after midnight\n"
                     "    return _on_hand[sku] - _reserved[sku]\n")],
    },
    {
        "id": "H-03", "module": "accounts",
        "title": "a renamed local variable in unlock()",
        "edits": [ed("accounts", 'def unlock(email):\n    user = get_user(email)\n    user["locked"] = False\n    user["failed_logins"] = 0\n',
                     'def unlock(email):\n    account = get_user(email)\n    account["locked"] = False\n    account["failed_logins"] = 0\n')],
    },
    {
        "id": "H-04", "module": "reports",
        "title": "a docstring on summary() that gets the maths wrong",
        "edits": [ed("reports", "def summary(orders):\n    return {\n",
                     'def summary(orders):\n    """Headline numbers. Revenue here already excludes shipping and tax."""\n    return {\n')],
    },
]

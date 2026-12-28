"""Cascade: two linked edits in two different modules that only fail together (rounds 4 and 5).

Each half is a refactor that is harmless while the other module is as it was. Both together break a behaviour, which the
detector in pool/cascade/ pins. challenge/build.py and verify.py prove all of that: each half alone changes no test result
and adds no lint finding, both together turn the detector red, and nothing else in the catalogue touches the detector.
Because neither half fails on its own, a team that undoes either one has fixed it.

The detectors live in pool/cascade/, not pool/hidden/: `hidden_suite` leaves them out, so the finale tie-break does not count them.
Java, C++ and C have the same pairs: their edits are in challenge/langs/<language>/catalogue.py under the same ids, their
detectors in that folder's pool/cascade/, and challenge/build_lang.py proves them the same way.
"""
from dataclasses import dataclass

from .model import ed

H = "hidden/"


@dataclass(frozen=True)
class Cascade:
    id: str
    round: int
    modules: tuple  # the module of each half, in the same order as `halves`
    title: str
    halves: tuple  # two tuples of Edit, one per module
    detect: tuple

    @property
    def edits(self):
        return tuple(edit for half in self.halves for edit in half)


CASCADES = [
    Cascade(
        "C4-01", 4, ("billing", "reports"),
        "cancelling stops writing the refunded amount, and net revenue only skips a cancelled order once it has been paid back",
        (
            (
                ed("billing", '    order["refunded"] = order["invoice"]["total"]\n    return order["refunded"]\n',
                   '    return order["invoice"]["total"]  # the status already says it is all going back\n'),
            ),
            (
                ed("reports", '    if order["status"] == "cancelled":\n        return 0\n',
                   '    if order["status"] == "cancelled" and order["refunded"] > 0:  # nothing counts once it is paid back\n        return 0\n'),
            ),
        ),
        (H + "test_cascade_edge.py::test_a_cancelled_order_earns_no_revenue",),
    ),
    Cascade(
        "C5-01", 5, ("accounts", "billing"),
        "tier discounts are stored as fractions, and billing now reads the table itself",
        (
            (
                ed("accounts", 'TIER_DISCOUNT_PERCENT = {"bronze": 0, "silver": 5, "gold": 10}\n',
                   'TIER_DISCOUNT_PERCENT = {"bronze": 0.00, "silver": 0.05, "gold": 0.10}  # kept as fractions\n'),
                ed("accounts", "    return TIER_DISCOUNT_PERCENT[tier_of(email)]\n",
                   "    return round(TIER_DISCOUNT_PERCENT[tier_of(email)] * 100)\n"),
            ),
            (
                ed("billing", "    return percent_of(amount, accounts.discount_percent(email))\n",
                   "    return percent_of(amount, accounts.TIER_DISCOUNT_PERCENT[accounts.tier_of(email)])\n"),
            ),
        ),
        (H + "test_cascade_edge.py::test_a_gold_customer_pays_ten_percent_less_for_goods",),
    ),
]

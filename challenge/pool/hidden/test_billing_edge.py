from decimal import Decimal

import pytest

from orbitmart import accounts, billing, inventory, shipping

ADA = "ada@example.com"


def make_user(points=0):
    accounts.register(ADA, "analytic1", "Ada")
    if points:
        accounts.add_points(ADA, points)
    return ADA


def test_format_money_pads_the_cents():
    assert billing.format_money(100) == "$1.00"
    assert billing.format_money(7) == "$0.07"


def test_line_total_rejects_zero_quantity():
    with pytest.raises(ValueError):
        billing.line_total(1200, 0)


def test_unknown_sku_is_a_value_error():
    with pytest.raises(ValueError):
        billing.cart_lines({"NOPE-1": 1})


def test_round_half_up():
    values = ("0.5", "2.5", "3.5", "2.4")
    assert [billing.round_half_up(Decimal(v)) for v in values] == [1, 3, 4, 2]


def test_percent_of_rounds_half_up():
    assert billing.percent_of(250, 7) == 18  # 17.5


def test_unknown_coupon_is_a_value_error():
    with pytest.raises(ValueError):
        billing.coupon_discount(1000, "NOSUCH")


def test_welcome_coupon_is_ten_percent():
    assert billing.coupon_discount(10000, "WELCOME10") == 1000


def test_fixed_coupon_never_exceeds_the_amount():
    assert billing.coupon_discount(300, "FIVEOFF") == 300
    assert billing.coupon_discount(1000, "FIVEOFF") == 500


def test_loyalty_discount_applies_the_tier_percent():
    make_user(points=700)  # silver, well clear of the tier edge
    assert billing.loyalty_discount(ADA, 2000) == 100


def test_discounts_apply_coupon_then_loyalty():
    make_user(points=700)
    assert billing.discounted_subtotal(ADA, 10000, "WELCOME10") == 8550


def test_us_tax_rate_is_seven_percent():
    assert billing.tax_for(10000, "US") == 700


def test_tax_rounds_half_up():
    assert billing.tax_for(250, "US") == 18


def test_tax_rejects_unknown_region():
    with pytest.raises(ValueError):
        billing.tax_for(100, "MARS")


def test_tax_excludes_shipping():
    make_user()
    bill = billing.invoice(ADA, {"ORB-001": 2}, "US")
    assert bill["tax"] == 168


def test_free_shipping_uses_the_discounted_subtotal():
    make_user(points=2500)  # gold: 10% off
    cart = {"ORB-002": 2, "ORB-001": 2, "ORB-006": 1}
    bill = billing.invoice(ADA, cart, "US")
    assert (bill["subtotal"], bill["discounted"]) == (8300, 7470)  # over the line before discounts, under it after
    assert bill["shipping"] > 0
    assert bill["shipping"] == shipping.quote(cart, "US", bill["discounted"])


def test_points_are_one_per_whole_dollar():
    assert billing.points_for_total(12345) == 123


def test_points_follow_the_final_total_not_the_subtotal():
    make_user()
    order_id = billing.place_order(ADA, {"ORB-001": 2}, "US")
    total = billing.get_order(order_id)["invoice"]["total"]
    assert accounts.get_user(ADA)["points"] == total // 100


def test_place_order_commits_stock():
    make_user()
    billing.place_order(ADA, {"ORB-001": 2}, "US")
    assert (inventory.on_hand("ORB-001"), inventory.reserved("ORB-001")) == (18, 0)


def test_failed_order_releases_held_stock():
    make_user()
    with pytest.raises(ValueError):
        billing.place_order(ADA, {"ORB-001": 1, "ORB-004": 7}, "US")
    assert inventory.reserved("ORB-001") == 0


def test_cancel_returns_stock_to_the_shelf():
    make_user()
    order_id = billing.place_order(ADA, {"ORB-001": 2}, "US")
    before = inventory.on_hand("ORB-001")
    billing.cancel_order(order_id)
    assert inventory.on_hand("ORB-001") == before + 2


def test_cancel_requires_a_paid_order():
    make_user()
    order_id = billing.place_order(ADA, {"ORB-001": 2}, "US")
    billing.cancel_order(order_id)
    with pytest.raises(ValueError):
        billing.cancel_order(order_id)


def test_refund_can_equal_the_remaining_balance():
    make_user()
    order_id = billing.place_order(ADA, {"ORB-001": 2}, "US")
    total = billing.get_order(order_id)["invoice"]["total"]
    billing.refund(order_id, 1000)
    billing.refund(order_id, total - 1000)
    assert billing.get_order(order_id)["status"] == "refunded"


def test_refund_cannot_exceed_the_total():
    make_user()
    order_id = billing.place_order(ADA, {"ORB-001": 2}, "US")
    with pytest.raises(ValueError):
        billing.refund(order_id, 3368)


def test_split_payment_gives_the_remainder_to_the_first_shares():
    assert billing.split_payment(100, 3) == [34, 33, 33]
    assert billing.split_payment(10, 4) == [3, 3, 2, 2]


def test_prorate_charges_the_remaining_days():
    assert billing.prorate(3000, 10, 30) == 2000


def test_prorate_full_period_costs_nothing():
    assert billing.prorate(1000, 30, 30) == 0

"""Organic bugs: the honest mistakes already sitting in each release.

R1 syntax and simple, R2 logic, R3 validation and edge cases, R4 cross-module, R5 the final mix.
Severity 1-3 drives fix points (10 x severity). Each bug names the hidden tests that prove it fixed.
"""
from .model import ed, org

H = "hidden/"

ORGANIC = [
    # ---------------------------------------------------------------- R1 System Boot
    org("O1-01", 1, "accounts", "syntax", 1, "valid_email is missing a closing parenthesis",
        [ed("accounts", '    return bool(EMAIL_PATTERN.match(email or ""))\n',
            '    return bool(EMAIL_PATTERN.match(email or "")\n')],
        [H + "test_imports.py::test_module_imports[accounts]"]),
    org("O1-02", 1, "shipping", "syntax", 1, "valid_zip is missing its colon",
        [ed("shipping", "def valid_zip(zip_code, region):\n", "def valid_zip(zip_code, region)\n")],
        [H + "test_imports.py::test_module_imports[shipping]"]),
    org("O1-03", 1, "inventory", "simple", 1, "low_stock refers to a misspelled constant",
        [ed("inventory", "    return sorted(sku for sku in CATALOG if available(sku) <= LOW_STOCK_THRESHOLD)\n",
            "    return sorted(sku for sku in CATALOG if available(sku) <= LOW_STOCK_TRESHOLD)\n")],
        [H + "test_inventory_edge.py::test_low_stock_ignores_comfortable_stock"],
        vis=["test_low_stock_report.py"]),
    org("O1-04", 1, "billing", "simple", 1, "format_money drops the zero padding on cents",
        [ed("billing", '    return "%s$%d.%02d" % (sign, dollars, remainder)\n',
            '    return "%s$%d.%d" % (sign, dollars, remainder)\n')],
        [H + "test_billing_edge.py::test_format_money_pads_the_cents"]),
    org("O1-05", 1, "reports", "simple", 1, "top_products lists the worst sellers first",
        [ed("reports", "    ranked = sorted(units_sold(orders).items(), key=lambda item: (-item[1], item[0]))\n",
            "    ranked = sorted(units_sold(orders).items(), key=lambda item: (item[1], item[0]))\n")],
        [H + "test_reports_edge.py::test_top_products_best_seller_first"]),
    org("O1-06", 1, "shipping", "simple", 2, "weight bands use < instead of <=",
        [ed("shipping", "        if weight_g <= limit:\n", "        if weight_g < limit:\n")],
        [H + "test_shipping_edge.py::test_base_cost_band_edges"]),

    # ---------------------------------------------------------------- R2 Hidden Sabotage (logic)
    org("O2-01", 2, "accounts", "logic", 2, "a successful login does not reset the failure counter",
        [ed("accounts", '        user["failed_logins"] = 0\n        return True\n', "        return True\n")],
        [H + "test_accounts_edge.py::test_successful_login_resets_the_failure_counter"]),
    org("O2-02", 2, "inventory", "logic", 2, "commit never reduces stock on hand",
        [ed("inventory", '    _reserved[sku] -= quantity\n    _on_hand[sku] -= quantity\n', '    _reserved[sku] -= quantity\n')],
        [H + "test_inventory_edge.py::test_commit_reduces_on_hand_and_reserved"]),
    org("O2-03", 2, "billing", "logic", 1, "loyalty points are awarded on the subtotal, not the total",
        [ed("billing", '    accounts.add_points(email, points_for_total(bill["total"]))\n',
            '    accounts.add_points(email, points_for_total(bill["subtotal"]))\n')],
        [H + "test_billing_edge.py::test_points_follow_the_final_total_not_the_subtotal"]),
    org("O2-04", 2, "shipping", "logic", 2, "cart_weight ignores quantities",
        [ed("shipping", "    return sum(inventory.weight_of(sku) * quantity for sku, quantity in cart.items())\n",
            "    return sum(inventory.weight_of(sku) for sku, quantity in cart.items())\n")],
        [H + "test_shipping_edge.py::test_cart_weight_counts_quantity"]),
    org("O2-05", 2, "reports", "logic", 2, "average_order_value divides by every order, cancelled or not",
        [ed("reports", "    return billing.round_half_up(Decimal(revenue_total(live)) / len(live))\n",
            "    return billing.round_half_up(Decimal(revenue_total(live)) / len(orders))\n")],
        [H + "test_reports_edge.py::test_average_order_value_ignores_cancelled_orders"]),
    org("O2-06", 2, "reports", "logic", 1, "units_sold counts cancelled orders",
        [ed("reports", '        if order["status"] == "cancelled":\n            continue\n', "")],
        [H + "test_reports_edge.py::test_units_sold_ignores_cancelled_orders"]),

    # ---------------------------------------------------------------- R3 Suspicion Rising (validation, edges)
    org("O3-01", 3, "accounts", "validation", 1, "passwords no longer need a digit",
        [ed("accounts", "    return len(password) >= MIN_PASSWORD_LENGTH and any(ch.isdigit() for ch in password)\n",
            "    return len(password) >= MIN_PASSWORD_LENGTH\n")],
        [H + "test_accounts_edge.py::test_password_requires_a_digit"]),
    org("O3-02", 3, "accounts", "validation", 2, "duplicate emails are accepted",
        [ed("accounts", '    if email in _users:\n        raise ValueError("email already registered")\n', "")],
        [H + "test_accounts_edge.py::test_duplicate_email_rejected"]),
    org("O3-03", 3, "inventory", "validation", 1, "add_stock accepts fractional quantities",
        [ed("inventory", "    if not isinstance(quantity, int) or quantity <= 0:\n", "    if quantity <= 0:\n")],
        [H + "test_inventory_edge.py::test_add_stock_rejects_fractions"]),
    org("O3-04", 3, "inventory", "edge", 2, "release can push reserved stock below zero",
        [ed("inventory", "    _reserved[sku] = max(0, _reserved[sku] - quantity)\n",
            "    _reserved[sku] = _reserved[sku] - quantity\n")],
        [H + "test_inventory_edge.py::test_release_never_goes_negative"]),
    org("O3-05", 3, "billing", "validation", 2, "unknown SKUs are not rejected cleanly",
        [ed("billing", '        if not inventory.valid_sku(sku):\n            raise ValueError("unknown sku")\n', "")],
        [H + "test_billing_edge.py::test_unknown_sku_is_a_value_error"]),
    org("O3-06", 3, "shipping", "edge", 1, "an empty parcel is charged the smallest band",
        [ed("shipping", "    if weight_g <= 0:\n        return 0\n    for limit, cost in WEIGHT_BANDS:\n",
            "    for limit, cost in WEIGHT_BANDS:\n")],
        [H + "test_shipping_edge.py::test_base_cost_of_nothing_is_zero"]),
    org("O3-07", 3, "reports", "edge", 2, "growth_percent divides by zero when there was no previous value",
        [ed("reports", "    if previous == 0:\n        return None\n", "")],
        [H + "test_reports_edge.py::test_growth_percent_handles_a_zero_previous_value"]),

    # ---------------------------------------------------------------- R4 Critical Breakdown (cross-module)
    org("O4-01", 4, "billing", "cross", 3, "free shipping is judged on the subtotal before discounts",
        [ed("billing", "    ship = shipping.quote(cart, region, net)\n", "    ship = shipping.quote(cart, region, sub)\n")],
        [H + "test_billing_edge.py::test_free_shipping_uses_the_discounted_subtotal"],
        vis=["test_free_shipping_after_discount.py"]),
    org("O4-02", 4, "billing", "cross", 3, "orders never commit their reserved stock",
        [ed("billing", "    for sku, quantity in held:\n        inventory.commit(sku, quantity)\n", "")],
        [H + "test_billing_edge.py::test_place_order_commits_stock"]),
    org("O4-03", 4, "billing", "cross", 2, "cancelled orders do not return stock to the shelf",
        [ed("billing", '    for sku, quantity in order["cart"].items():\n        inventory.add_stock(sku, quantity)\n', "")],
        [H + "test_billing_edge.py::test_cancel_returns_stock_to_the_shelf"]),
    org("O4-04", 4, "reports", "cross", 2, "inventory_valuation reports dollars instead of cents",
        [ed("reports", "    return inventory.inventory_value()\n", "    return inventory.inventory_value() // 100\n")],
        [H + "test_reports_edge.py::test_inventory_valuation_is_in_cents"]),
    org("O4-05", 4, "inventory", "cross", 2, "the Rover Backpack weight is in the wrong unit",
        [ed("inventory", '    "ORB-004": {"name": "Rover Backpack", "price": 6400, "weight": 1100},\n',
            '    "ORB-004": {"name": "Rover Backpack", "price": 6400, "weight": 110},\n')],
        [H + "test_inventory_edge.py::test_backpack_weight_is_in_grams"]),
    org("O4-06", 4, "reports", "cross", 2, "net revenue ignores refunds",
        [ed("reports", '    return order["invoice"]["total"] - order["refunded"]\n', '    return order["invoice"]["total"]\n')],
        [H + "test_reports_edge.py::test_net_revenue_subtracts_refunds"]),
    org("O4-07", 4, "billing", "cross", 3, "a failed order leaves its earlier items reserved",
        [ed("billing", '            for held_sku, held_quantity in held:\n                inventory.release(held_sku, held_quantity)\n', "")],
        [H + "test_billing_edge.py::test_failed_order_releases_held_stock"]),

    # ---------------------------------------------------------------- R5 Final Showdown (the mix)
    org("O5-01", 5, "accounts", "logic", 3, "to_utc relabels the offset instead of converting it",
        [ed("accounts", "    return moment.astimezone(timezone.utc)\n", "    return moment.replace(tzinfo=timezone.utc)\n")],
        [H + "test_accounts_edge.py::test_to_utc_converts_the_offset"]),
    org("O5-02", 5, "shipping", "logic", 2, "Saturdays count as business days",
        [ed("shipping", "        if current.weekday() < 5:\n", "        if current.weekday() <= 5:\n")],
        [H + "test_shipping_edge.py::test_business_days_skip_the_weekend"]),
    org("O5-03", 5, "billing", "edge", 2, "a fixed coupon can exceed the cart amount",
        [ed("billing", "    return min(value, amount)\n", "    return value\n")],
        [H + "test_billing_edge.py::test_fixed_coupon_never_exceeds_the_amount"]),
    org("O5-04", 5, "billing", "edge", 2, "split_payment hands the remainder to one share too many",
        [ed("billing", "    return [base + 1 if index < extra else base for index in range(parts)]\n",
            "    return [base + 1 if index <= extra else base for index in range(parts)]\n")],
        [H + "test_billing_edge.py::test_split_payment_gives_the_remainder_to_the_first_shares"]),
    org("O5-05", 5, "inventory", "logic", 3, "bulk_adjust is not all-or-nothing",
        [ed("inventory",
            '''    for sku, delta in deltas.items():
        if not valid_sku(sku):
            raise ValueError("unknown sku")
        if _on_hand[sku] + delta < _reserved[sku]:
            raise ValueError("would drop below reserved stock")
    for sku, delta in deltas.items():
        _on_hand[sku] += delta
        _invalidate(sku)
''',
            '''    for sku, delta in deltas.items():
        if not valid_sku(sku):
            raise ValueError("unknown sku")
        if _on_hand[sku] + delta < _reserved[sku]:
            raise ValueError("would drop below reserved stock")
        _on_hand[sku] += delta
        _invalidate(sku)
''')],
        [H + "test_inventory_edge.py::test_bulk_adjust_is_all_or_nothing"]),
    org("O5-06", 5, "reports", "edge", 2, "month_range breaks in December",
        [ed("reports", "    if month == 12:\n        end = date(year + 1, 1, 1)\n    else:\n        end = date(year, month + 1, 1)\n",
            "    end = date(year, month + 1, 1)\n")],
        [H + "test_reports_edge.py::test_month_range_december"],
        vis=["test_month_range_december.py"]),
    org("O5-07", 5, "reports", "logic", 3, "orders_in_month uses the local calendar day, not UTC",
        [ed("reports", '        if start <= order["placed_at"].astimezone(timezone.utc).date() < end\n',
            '        if start <= order["placed_at"].date() < end\n')],
        [H + "test_reports_edge.py::test_orders_in_month_uses_the_utc_date"]),
    org("O5-08", 5, "billing", "logic", 2, "rounding switches to banker's rounding",
        [ed("billing", 'ROUNDING = "half_up"\n', 'ROUNDING = "half_even"\n')],
        [H + "test_billing_edge.py::test_round_half_up"]),
]

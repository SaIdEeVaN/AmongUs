from datetime import date, datetime, timezone

import pytest

from orbitmart import shipping

WED = datetime(2026, 3, 4, 10, 0, tzinfo=timezone.utc)


def test_base_cost_of_nothing_is_zero():
    assert shipping.base_cost(0) == 0


def test_base_cost_band_edges():
    weights = (500, 501, 1000, 1001, 2000, 2001, 5000)
    assert [shipping.base_cost(w) for w in weights] == [499, 799, 799, 1199, 1199, 1999, 1999]


def test_overweight_rounds_up_to_the_next_kilo():
    assert [shipping.base_cost(w) for w in (5001, 6000, 6001)] == [2399, 2399, 2799]


def test_region_cost_rounds_half_up():
    assert shipping.region_cost(499, "EU") == 749
    assert shipping.region_cost(1199, "EU") == 1799


def test_region_multiplier_india():
    assert shipping.region_cost(1000, "IN") == 1200


def test_free_shipping_starts_exactly_at_the_threshold():
    cart = {"ORB-001": 1}
    assert shipping.quote(cart, "US", 7499) == 499
    assert shipping.quote(cart, "US", 7500) == 0


def test_quote_rejects_unknown_region():
    with pytest.raises(ValueError):
        shipping.quote({"ORB-001": 1}, "MARS", 100)


def test_empty_cart_ships_for_free():
    assert shipping.quote({}, "US", 0) == 0


def test_cart_weight_counts_quantity():
    assert shipping.cart_weight({"ORB-001": 3}) == 1050


def test_india_zip_has_six_digits():
    assert shipping.valid_zip("560001", "IN") is True
    assert shipping.valid_zip("56000", "IN") is False


def test_eu_zip_allows_four_or_five_digits():
    assert shipping.valid_zip("1011", "EU") is True
    assert shipping.valid_zip("10115", "EU") is True
    assert shipping.valid_zip("101", "EU") is False


def test_business_days_skip_the_weekend():
    assert shipping.add_business_days(date(2026, 3, 6), 1) == date(2026, 3, 9)


def test_cutoff_hour_is_exclusive():
    assert shipping.ship_date(WED.replace(hour=13, minute=59)) == date(2026, 3, 4)
    assert shipping.ship_date(WED.replace(hour=14, minute=0)) == date(2026, 3, 5)


def test_cutoff_uses_the_utc_hour():
    assert shipping.ship_date(WED.replace(hour=9)) == date(2026, 3, 4)


def test_weekend_orders_ship_monday():
    assert shipping.ship_date(datetime(2026, 3, 7, 9, 0, tzinfo=timezone.utc)) == date(2026, 3, 9)


def test_us_transit_is_three_business_days():
    assert shipping.estimate_delivery(WED, "US") == date(2026, 3, 9)


def test_eu_transit_is_six_business_days():
    shipped = shipping.ship_date(WED)
    assert shipping.estimate_delivery(WED, "EU") == shipping.add_business_days(shipped, 6)


def test_late_orders_start_transit_the_next_day():
    assert shipping.estimate_delivery(WED.replace(hour=15), "US") == date(2026, 3, 10)


def test_pick_carrier_two_kilo_boundary():
    assert shipping.pick_carrier(2000, "US") == "speedy"
    assert shipping.pick_carrier(2001, "US") == "freight"


def test_tracking_number_is_zero_padded():
    assert shipping.tracking_number(42, "speedy") == "ORB-SPEEDY-000042"


def test_parse_address_rejects_an_empty_part():
    with pytest.raises(ValueError):
        shipping.parse_address("1 Main St,,62704")


def test_parse_address_splits_three_parts():
    parsed = shipping.parse_address("12 Main St, Springfield, 62704")
    assert parsed == {"street": "12 Main St", "city": "Springfield", "zip": "62704"}


def test_format_weight_in_kilograms():
    assert shipping.format_weight(1250) == "1.25 kg"

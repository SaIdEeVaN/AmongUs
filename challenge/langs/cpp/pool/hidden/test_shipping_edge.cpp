#include "testkit/check.hpp"
#include "orbitmart/shipping.hpp"

using namespace orbitmart;

static const calendar::DateTime WED = utc(2026, 3, 4, 10, 0);

static std::vector<int> costs(std::initializer_list<int> weights) {
    std::vector<int> out = {};
    for (int weight : weights) {
        out.push_back(shipping::base_cost(weight));
    }
    return out;
}

TEST(test_base_cost_of_nothing_is_zero) {
    assert_equal(0, shipping::base_cost(0));
}

TEST(test_base_cost_band_edges) {
    assert_equal({499, 799, 799, 1199, 1199, 1999, 1999}, costs({500, 501, 1000, 1001, 2000, 2001, 5000}));
}

TEST(test_overweight_rounds_up_to_the_next_kilo) {
    assert_equal({2399, 2399, 2799}, costs({5001, 6000, 6001}));
}

TEST(test_region_cost_rounds_half_up) {
    assert_equal(749, shipping::region_cost(499, "EU"));
    assert_equal(1799, shipping::region_cost(1199, "EU"));
}

TEST(test_region_multiplier_india) {
    assert_equal(1200, shipping::region_cost(1000, "IN"));
}

TEST(test_free_shipping_starts_exactly_at_the_threshold) {
    Cart basket = cart("ORB-001", 1);
    assert_equal(499, shipping::quote(basket, "US", 7499));
    assert_equal(0, shipping::quote(basket, "US", 7500));
}

TEST(test_quote_rejects_unknown_region) {
    assert_throws<std::invalid_argument>([&] { shipping::quote(cart("ORB-001", 1), "MARS", 100); });
}

TEST(test_empty_cart_ships_for_free) {
    assert_equal(0, shipping::quote(cart(), "US", 0));
}

TEST(test_cart_weight_counts_quantity) {
    assert_equal(1050, shipping::cart_weight(cart("ORB-001", 3)));
}

TEST(test_india_zip_has_six_digits) {
    assert_true(shipping::valid_zip("560001", "IN"));
    assert_false(shipping::valid_zip("56000", "IN"));
}

TEST(test_eu_zip_allows_four_or_five_digits) {
    assert_true(shipping::valid_zip("1011", "EU"));
    assert_true(shipping::valid_zip("10115", "EU"));
    assert_false(shipping::valid_zip("101", "EU"));
}

TEST(test_business_days_skip_the_weekend) {
    assert_equal(date(2026, 3, 9), shipping::add_business_days(date(2026, 3, 6), 1));
}

TEST(test_cutoff_hour_is_exclusive) {
    assert_equal(date(2026, 3, 4), shipping::ship_date(utc(2026, 3, 4, 13, 59)));
    assert_equal(date(2026, 3, 5), shipping::ship_date(utc(2026, 3, 4, 14, 0)));
}

TEST(test_cutoff_uses_the_utc_hour) {
    assert_equal(date(2026, 3, 4), shipping::ship_date(utc(2026, 3, 4, 9, 0)));
}

TEST(test_weekend_orders_ship_monday) {
    assert_equal(date(2026, 3, 9), shipping::ship_date(utc(2026, 3, 7, 9, 0)));
}

TEST(test_us_transit_is_three_business_days) {
    assert_equal(date(2026, 3, 9), shipping::estimate_delivery(WED, "US"));
}

TEST(test_eu_transit_is_six_business_days) {
    assert_equal(shipping::add_business_days(shipping::ship_date(WED), 6), shipping::estimate_delivery(WED, "EU"));
}

TEST(test_late_orders_start_transit_the_next_day) {
    assert_equal(date(2026, 3, 10), shipping::estimate_delivery(utc(2026, 3, 4, 15, 0), "US"));
}

TEST(test_pick_carrier_two_kilo_boundary) {
    assert_equal("speedy", shipping::pick_carrier(2000, "US"));
    assert_equal("freight", shipping::pick_carrier(2001, "US"));
}

TEST(test_tracking_number_is_zero_padded) {
    assert_equal("ORB-SPEEDY-000042", shipping::tracking_number(42, "speedy"));
}

TEST(test_parse_address_rejects_an_empty_part) {
    assert_throws<std::invalid_argument>([&] { shipping::parse_address("1 Main St,,62704"); });
}

TEST(test_parse_address_splits_three_parts) {
    assert_equal(shipping::Address{"12 Main St", "Springfield", "62704"}, shipping::parse_address("12 Main St, Springfield, 62704"));
}

TEST(test_format_weight_in_kilograms) {
    assert_equal("1.25 kg", shipping::format_weight(1250));
}

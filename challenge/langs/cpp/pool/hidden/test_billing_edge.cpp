#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"
#include "orbitmart/inventory.hpp"
#include "orbitmart/shipping.hpp"
#include "orbitmart/billing.hpp"

using namespace orbitmart;

static const std::string ADA = "ada@example.com";

static std::string makeUser(int points) {
    accounts::register_user(ADA, "analytic1", "Ada");
    if (points > 0) {
        accounts::add_points(ADA, points);
    }
    return ADA;
}

static std::string makeUser() {
    return makeUser(0);
}

TEST(test_format_money_pads_the_cents) {
    assert_equal("$1.00", billing::format_money(100));
    assert_equal("$0.07", billing::format_money(7));
}

TEST(test_line_total_rejects_zero_quantity) {
    assert_throws<std::invalid_argument>([&] { billing::line_total(1200, 0); });
}

TEST(test_unknown_sku_is_a_value_error) {
    assert_throws<std::invalid_argument>([&] { billing::cart_lines(cart("NOPE-1", 1)); });
}

TEST(test_round_half_up) {
    std::vector<int> rounded = {};
    for (int tenths : {5, 25, 35, 24}) {  // 0.5, 2.5, 3.5 and 2.4
        rounded.push_back(billing::round_half_up(tenths, 10));
    }
    assert_equal({1, 3, 4, 2}, rounded);
}

TEST(test_percent_of_rounds_half_up) {
    assert_equal(18, billing::percent_of(250, 7)); // 17.5
}

TEST(test_unknown_coupon_is_a_value_error) {
    assert_throws<std::invalid_argument>([&] { billing::coupon_discount(1000, "NOSUCH"); });
}

TEST(test_welcome_coupon_is_ten_percent) {
    assert_equal(1000, billing::coupon_discount(10000, "WELCOME10"));
}

TEST(test_fixed_coupon_never_exceeds_the_amount) {
    assert_equal(300, billing::coupon_discount(300, "FIVEOFF"));
    assert_equal(500, billing::coupon_discount(1000, "FIVEOFF"));
}

TEST(test_loyalty_discount_applies_the_tier_percent) {
    makeUser(700); // silver, well clear of the tier edge
    assert_equal(100, billing::loyalty_discount(ADA, 2000));
}

TEST(test_discounts_apply_coupon_then_loyalty) {
    makeUser(700);
    assert_equal(8550, billing::discounted_subtotal(ADA, 10000, "WELCOME10"));
}

TEST(test_us_tax_rate_is_seven_percent) {
    assert_equal(700, billing::tax_for(10000, "US"));
}

TEST(test_tax_rounds_half_up) {
    assert_equal(18, billing::tax_for(250, "US"));
}

TEST(test_tax_rejects_unknown_region) {
    assert_throws<std::invalid_argument>([&] { billing::tax_for(100, "MARS"); });
}

TEST(test_tax_excludes_shipping) {
    makeUser();
    billing::Invoice bill = billing::invoice(ADA, cart("ORB-001", 2), "US");
    assert_equal(168, bill.tax);
}

TEST(test_free_shipping_uses_the_discounted_subtotal) {
    makeUser(2500); // gold: 10% off
    Cart basket = cart("ORB-002", 2, "ORB-001", 2, "ORB-006", 1);
    billing::Invoice bill = billing::invoice(ADA, basket, "US");
    assert_equal({8300, 7470}, std::vector{bill.subtotal, bill.discounted}); // over the line before discounts, under it after
    assert_true(bill.shipping > 0);
    assert_equal(shipping::quote(basket, "US", bill.discounted), bill.shipping);
}

TEST(test_points_are_one_per_whole_dollar) {
    assert_equal(123, billing::points_for_total(12345));
}

TEST(test_points_follow_the_final_total_not_the_subtotal) {
    makeUser();
    int orderId = billing::place_order(ADA, cart("ORB-001", 2), "US");
    int total = billing::get_order(orderId)->invoice.total;
    assert_equal(total / 100, accounts::get_user(ADA)->points);
}

TEST(test_place_order_commits_stock) {
    makeUser();
    billing::place_order(ADA, cart("ORB-001", 2), "US");
    assert_equal({18, 0}, std::vector{inventory::on_hand("ORB-001"), inventory::reserved("ORB-001")});
}

TEST(test_failed_order_releases_held_stock) {
    makeUser();
    assert_throws<std::invalid_argument>([&] { billing::place_order(ADA, cart("ORB-001", 1, "ORB-004", 7), "US"); });
    assert_equal(0, inventory::reserved("ORB-001"));
}

TEST(test_cancel_returns_stock_to_the_shelf) {
    makeUser();
    int orderId = billing::place_order(ADA, cart("ORB-001", 2), "US");
    int before = inventory::on_hand("ORB-001");
    billing::cancel_order(orderId);
    assert_equal(before + 2, inventory::on_hand("ORB-001"));
}

TEST(test_cancel_requires_a_paid_order) {
    makeUser();
    int orderId = billing::place_order(ADA, cart("ORB-001", 2), "US");
    billing::cancel_order(orderId);
    assert_throws<std::invalid_argument>([&] { billing::cancel_order(orderId); });
}

TEST(test_refund_can_equal_the_remaining_balance) {
    makeUser();
    int orderId = billing::place_order(ADA, cart("ORB-001", 2), "US");
    int total = billing::get_order(orderId)->invoice.total;
    billing::refund(orderId, 1000);
    billing::refund(orderId, total - 1000);
    assert_equal("refunded", billing::get_order(orderId)->status);
}

TEST(test_refund_cannot_exceed_the_total) {
    makeUser();
    int orderId = billing::place_order(ADA, cart("ORB-001", 2), "US");
    assert_throws<std::invalid_argument>([&] { billing::refund(orderId, 3368); });
}

TEST(test_split_payment_gives_the_remainder_to_the_first_shares) {
    assert_equal({34, 33, 33}, billing::split_payment(100, 3));
    assert_equal({3, 3, 2, 2}, billing::split_payment(10, 4));
}

TEST(test_prorate_charges_the_remaining_days) {
    assert_equal(2000, billing::prorate(3000, 10, 30));
}

TEST(test_prorate_full_period_costs_nothing) {
    assert_equal(0, billing::prorate(1000, 30, 30));
}

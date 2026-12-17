#include "testkit/check.h"
#include "orbitmart/accounts.h"
#include "orbitmart/inventory.h"
#include "orbitmart/shipping.h"
#include "orbitmart/billing.h"

static const char* const ADA = "ada@example.com";

static const char* makeUser(int points) {
    register_user(ADA, "analytic1", "Ada");
    if (points > 0) {
        add_points(ADA, points);
    }
    return ADA;
}

static const char* make_ada(void) {
    return makeUser(0);
}

TEST(test_format_money_pads_the_cents) {
    assert_equal("$1.00", format_money(100));
    assert_equal("$0.07", format_money(7));
}

TEST(test_line_total_rejects_zero_quantity) {
    assert_fails(line_total(1200, 0));
}

TEST(test_unknown_sku_is_a_value_error) {
    Line lines[CART_MAX_LINES];
    assert_fails(cart_lines(cart("NOPE-1", 1), lines));
}

TEST(test_round_half_up) {
    /* 0.5, 2.5, 3.5 and 2.4 */
    assert_ints(NUMBERS(round_half_up(5, 10), round_half_up(25, 10), round_half_up(35, 10), round_half_up(24, 10)), 1, 3, 4, 2);
}

TEST(test_percent_of_rounds_half_up) {
    assert_equal(18, percent_of(250, 7)); // 17.5
}

TEST(test_unknown_coupon_is_a_value_error) {
    assert_fails(coupon_discount(1000, "NOSUCH"));
}

TEST(test_welcome_coupon_is_ten_percent) {
    assert_equal(1000, coupon_discount(10000, "WELCOME10"));
}

TEST(test_fixed_coupon_never_exceeds_the_amount) {
    assert_equal(300, coupon_discount(300, "FIVEOFF"));
    assert_equal(500, coupon_discount(1000, "FIVEOFF"));
}

TEST(test_loyalty_discount_applies_the_tier_percent) {
    makeUser(700); // silver, well clear of the tier edge
    assert_equal(100, loyalty_discount(ADA, 2000));
}

TEST(test_discounts_apply_coupon_then_loyalty) {
    makeUser(700);
    assert_equal(8550, discounted_subtotal(ADA, 10000, "WELCOME10"));
}

TEST(test_us_tax_rate_is_seven_percent) {
    assert_equal(700, tax_for(10000, "US"));
}

TEST(test_tax_rounds_half_up) {
    assert_equal(18, tax_for(250, "US"));
}

TEST(test_tax_rejects_unknown_region) {
    assert_fails(tax_for(100, "MARS"));
}

TEST(test_tax_excludes_shipping) {
    make_ada();
    Invoice bill = invoice(ADA, cart("ORB-001", 2), "US", NULL);
    assert_equal(168, bill.tax);
}

TEST(test_free_shipping_uses_the_discounted_subtotal) {
    makeUser(2500); // gold: 10% off
    Cart basket = cart("ORB-002", 2, "ORB-001", 2, "ORB-006", 1);
    Invoice bill = invoice(ADA, basket, "US", NULL);
    assert_ints(NUMBERS(bill.subtotal, bill.discounted), 8300, 7470); // over the line before discounts, under it after
    assert_true(bill.shipping > 0);
    assert_equal(quote(basket, "US", bill.discounted), bill.shipping);
}

TEST(test_points_are_one_per_whole_dollar) {
    assert_equal(123, points_for_total(12345));
}

TEST(test_points_follow_the_final_total_not_the_subtotal) {
    make_ada();
    int orderId = place_order(ADA, cart("ORB-001", 2), "US", NULL, NULL);
    int total = get_order(orderId)->invoice.total;
    assert_equal(total / 100, get_user(ADA)->points);
}

TEST(test_place_order_commits_stock) {
    make_ada();
    place_order(ADA, cart("ORB-001", 2), "US", NULL, NULL);
    assert_ints(NUMBERS(on_hand("ORB-001"), reserved("ORB-001")), 18, 0);
}

TEST(test_failed_order_releases_held_stock) {
    make_ada();
    assert_fails(place_order(ADA, cart("ORB-001", 1, "ORB-004", 7), "US", NULL, NULL));
    assert_equal(0, reserved("ORB-001"));
}

TEST(test_cancel_returns_stock_to_the_shelf) {
    make_ada();
    int orderId = place_order(ADA, cart("ORB-001", 2), "US", NULL, NULL);
    int before = on_hand("ORB-001");
    cancel_order(orderId);
    assert_equal(before + 2, on_hand("ORB-001"));
}

TEST(test_cancel_requires_a_paid_order) {
    make_ada();
    int orderId = place_order(ADA, cart("ORB-001", 2), "US", NULL, NULL);
    cancel_order(orderId);
    assert_fails(cancel_order(orderId));
}

TEST(test_refund_can_equal_the_remaining_balance) {
    make_ada();
    int orderId = place_order(ADA, cart("ORB-001", 2), "US", NULL, NULL);
    int total = get_order(orderId)->invoice.total;
    refund(orderId, 1000);
    refund(orderId, total - 1000);
    assert_equal("refunded", get_order(orderId)->status);
}

TEST(test_refund_cannot_exceed_the_total) {
    make_ada();
    int orderId = place_order(ADA, cart("ORB-001", 2), "US", NULL, NULL);
    assert_fails(refund(orderId, 3368));
}

TEST(test_split_payment_gives_the_remainder_to_the_first_shares) {
    assert_ints(split_payment(100, 3), 34, 33, 33);
    assert_ints(split_payment(10, 4), 3, 3, 2, 2);
}

TEST(test_prorate_charges_the_remaining_days) {
    assert_equal(2000, prorate(3000, 10, 30));
}

TEST(test_prorate_full_period_costs_nothing) {
    assert_equal(0, prorate(1000, 30, 30));
}

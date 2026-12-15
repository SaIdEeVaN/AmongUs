#include "testkit/check.h"
#include "orbitmart/accounts.h"
#include "orbitmart/inventory.h"
#include "orbitmart/shipping.h"
#include "orbitmart/billing.h"
#include "orbitmart/reports.h"

/** Behaviour that must keep working. Not tied to any single bug or sabotage. */
static const char* const ADA = "ada@example.com";

TEST(test_register_and_login_round_trip) {
    register_user(ADA, "analytic1", "Ada");
    assert_true(login(ADA, "analytic1"));
    assert_false(login("nobody@example.com", "analytic1"));
}

TEST(test_invoice_with_welcome_coupon) {
    register_user(ADA, "analytic1", "Ada");
    Invoice bill = invoice(ADA, cart("ORB-001", 2, "ORB-003", 1), "US", "WELCOME10");
    assert_ints(NUMBERS(bill.discounted, bill.shipping, bill.tax, bill.total), 2880, 799, 202, 3881);
}

TEST(test_insufficient_stock_is_rejected) {
    register_user(ADA, "analytic1", "Ada");
    assert_fails(place_order(ADA, cart("ORB-004", 7), "US", NULL, NULL));
}

TEST(test_partial_refund_keeps_the_order_paid) {
    register_user(ADA, "analytic1", "Ada");
    int orderId = place_order(ADA, cart("ORB-001", 2), "US", NULL, NULL);
    assert_equal(100, refund(orderId, 100));
    assert_equal("paid", get_order(orderId)->status);
}

TEST(test_cancel_refunds_the_whole_total) {
    register_user(ADA, "analytic1", "Ada");
    int orderId = place_order(ADA, cart("ORB-001", 2), "US", NULL, NULL);
    assert_equal(3367, cancel_order(orderId));
}

TEST(test_summary_headline_numbers) {
    register_user(ADA, "analytic1", "Ada");
    register_user("bob@example.com", "builder123", "Bob");
    place_order(ADA, cart("ORB-001", 2), "US", NULL, when(utc(2026, 3, 2, 12, 0)));
    place_order("bob@example.com", cart("ORB-006", 2, "ORB-001", 1), "US", NULL, when(utc(2026, 3, 3, 12, 0)));
    OrderList orders = all_orders();
    Summary headline = summary(ORDERS(orders));
    assert_ints(NUMBERS(headline.orders, headline.revenue, headline.average, headline.top.count), 2, 7376, 3688, 1);
    assert_equal("ORB-001", headline.top.items[0].key);
    assert_equal(3, headline.top.items[0].amount);
}

TEST(test_inventory_search_finds_partial_names) {
    assert_strings(search("nebula"), "ORB-003");
}

TEST(test_stock_report_lists_every_sku) {
    StockReport report = stock_report();
    assert_equal(CATALOG_SIZE, report.count);
    for (int i = 0; i < CATALOG_SIZE; i++) {
        assert_equal(CATALOG[i].sku, report.rows[i].sku);
    }
}

TEST(test_email_masking_and_name_display_work_together) {
    register_user("Grace.Hopper@example.com", "cobol1959", "grace hopper");
    assert_equal("Grace Hopper", display_name("grace.hopper@example.com"));
}

TEST(test_initials_come_from_the_display_name) {
    register_user("grace.hopper@example.com", "cobol1959", "grace brewster hopper");
    assert_equal("GBH", initials("grace.hopper@example.com"));
}

TEST(test_session_valid_inside_the_window) {
    assert_true(session_valid(utc(2026, 3, 4, 9, 0), utc(2026, 3, 4, 9, 10)));
}

TEST(test_delivery_estimate_for_a_same_day_us_order) {
    assert_equal(date(2026, 3, 9), estimate_delivery(utc(2026, 3, 4, 10, 0), "US"));
}

TEST(test_percent_one_decimal_handles_whole_numbers) {
    assert_equal(25.0, percent_one_decimal(1, 4));
}

#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"
#include "orbitmart/inventory.hpp"
#include "orbitmart/shipping.hpp"
#include "orbitmart/billing.hpp"
#include "orbitmart/reports.hpp"

using namespace orbitmart;

/** Behaviour that must keep working. Not tied to any single bug or sabotage. */
static const std::string ADA = "ada@example.com";

TEST(test_register_and_login_round_trip) {
    accounts::register_user(ADA, "analytic1", "Ada");
    assert_true(accounts::login(ADA, "analytic1"));
    assert_false(accounts::login("nobody@example.com", "analytic1"));
}

TEST(test_invoice_with_welcome_coupon) {
    accounts::register_user(ADA, "analytic1", "Ada");
    billing::Invoice bill = billing::invoice(ADA, cart("ORB-001", 2, "ORB-003", 1), "US", "WELCOME10");
    assert_equal({2880, 799, 202, 3881}, std::vector{bill.discounted, bill.shipping, bill.tax, bill.total});
}

TEST(test_insufficient_stock_is_rejected) {
    accounts::register_user(ADA, "analytic1", "Ada");
    assert_throws<std::invalid_argument>([&] { billing::place_order(ADA, cart("ORB-004", 7), "US"); });
}

TEST(test_partial_refund_keeps_the_order_paid) {
    accounts::register_user(ADA, "analytic1", "Ada");
    int orderId = billing::place_order(ADA, cart("ORB-001", 2), "US");
    assert_equal(100, billing::refund(orderId, 100));
    assert_equal("paid", billing::get_order(orderId)->status);
}

TEST(test_cancel_refunds_the_whole_total) {
    accounts::register_user(ADA, "analytic1", "Ada");
    int orderId = billing::place_order(ADA, cart("ORB-001", 2), "US");
    assert_equal(3367, billing::cancel_order(orderId));
}

TEST(test_summary_headline_numbers) {
    accounts::register_user(ADA, "analytic1", "Ada");
    accounts::register_user("bob@example.com", "builder123", "Bob");
    billing::place_order(ADA, cart("ORB-001", 2), "US", std::nullopt, utc(2026, 3, 2, 12, 0));
    billing::place_order("bob@example.com", cart("ORB-006", 2, "ORB-001", 1), "US", std::nullopt, utc(2026, 3, 3, 12, 0));
    assert_equal(reports::Summary{2, 7376, 3688, std::vector{reports::Ranked{"ORB-001", 3}}}, reports::summary(billing::all_orders()));
}

TEST(test_inventory_search_finds_partial_names) {
    assert_equal({"ORB-003"}, inventory::search("nebula"));
}

TEST(test_stock_report_lists_every_sku) {
    std::vector<std::string> skus = {};
    for (inventory::StockRow row : inventory::stock_report()) {
        skus.push_back(row.sku);
    }
    assert_equal(keys(inventory::CATALOG), skus);
}

TEST(test_email_masking_and_name_display_work_together) {
    accounts::register_user("Grace.Hopper@example.com", "cobol1959", "grace hopper");
    assert_equal("Grace Hopper", accounts::display_name("grace.hopper@example.com"));
}

TEST(test_initials_come_from_the_display_name) {
    accounts::register_user("grace.hopper@example.com", "cobol1959", "grace brewster hopper");
    assert_equal("GBH", accounts::initials("grace.hopper@example.com"));
}

TEST(test_session_valid_inside_the_window) {
    assert_true(accounts::session_valid(utc(2026, 3, 4, 9, 0), utc(2026, 3, 4, 9, 10)));
}

TEST(test_delivery_estimate_for_a_same_day_us_order) {
    assert_equal("2026-03-09", shipping::estimate_delivery(utc(2026, 3, 4, 10, 0), "US").to_string());
}

TEST(test_percent_one_decimal_handles_whole_numbers) {
    assert_equal(25.0, reports::percent_one_decimal(1, 4));
}

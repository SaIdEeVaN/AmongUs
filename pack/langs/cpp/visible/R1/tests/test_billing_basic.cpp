#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"
#include "orbitmart/inventory.hpp"
#include "orbitmart/billing.hpp"

using namespace orbitmart;

TEST(test_line_total) {
    assert_equal(3600, billing::line_total(1200, 3));
}

TEST(test_format_money) {
    assert_equal("$12.05", billing::format_money(1205));
    assert_equal("-$0.05", billing::format_money(-5));
}

TEST(test_invoice_us_basic) {
    accounts::register_user("ada@example.com", "analytic1", "Ada");
    billing::Invoice bill = billing::invoice("ada@example.com", cart("ORB-001", 2, "ORB-003", 1), "US");
    assert_equal(3200, bill.subtotal);
    assert_equal(799, bill.shipping);
    assert_equal(224, bill.tax);
    assert_equal(4223, bill.total);
}

TEST(test_place_order_takes_stock_and_awards_points) {
    accounts::register_user("ada@example.com", "analytic1", "Ada");
    int orderId = billing::place_order("ada@example.com", cart("ORB-001", 2), "US");
    assert_equal("paid", billing::get_order(orderId)->status);
    assert_equal(18, inventory::on_hand("ORB-001"));
    assert_equal(33, accounts::get_user("ada@example.com")->points);
}

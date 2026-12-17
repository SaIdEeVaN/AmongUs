#include "testkit/check.h"
#include "orbitmart/accounts.h"
#include "orbitmart/inventory.h"
#include "orbitmart/billing.h"

TEST(test_line_total) {
    assert_equal(3600, line_total(1200, 3));
}

TEST(test_format_money) {
    assert_equal("$12.05", format_money(1205));
    assert_equal("-$0.05", format_money(-5));
}

TEST(test_invoice_us_basic) {
    register_user("ada@example.com", "analytic1", "Ada");
    Invoice bill = invoice("ada@example.com", cart("ORB-001", 2, "ORB-003", 1), "US", NULL);
    assert_equal(3200, bill.subtotal);
    assert_equal(799, bill.shipping);
    assert_equal(224, bill.tax);
    assert_equal(4223, bill.total);
}

TEST(test_place_order_takes_stock_and_awards_points) {
    register_user("ada@example.com", "analytic1", "Ada");
    int orderId = place_order("ada@example.com", cart("ORB-001", 2), "US", NULL, NULL);
    assert_equal("paid", get_order(orderId)->status);
    assert_equal(18, on_hand("ORB-001"));
    assert_equal(33, get_user("ada@example.com")->points);
}

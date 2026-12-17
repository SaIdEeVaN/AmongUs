#include "testkit/check.h"
#include "orbitmart/accounts.h"
#include "orbitmart/billing.h"
#include "orbitmart/reports.h"

static OrderList two_orders(void) {
    register_user("ada@example.com", "analytic1", "Ada");
    register_user("bob@example.com", "builder123", "Bob");
    place_order("ada@example.com", cart("ORB-001", 2), "US", NULL, when(utc(2026, 3, 2, 12, 0)));
    place_order("bob@example.com", cart("ORB-006", 2, "ORB-001", 1), "US", NULL, when(utc(2026, 3, 3, 12, 0)));
    return all_orders();
}

TEST(test_revenue_total) {
    OrderList orders = two_orders();
    assert_equal(3367 + 4009, revenue_total(ORDERS(orders)));
}

TEST(test_top_products_best_seller_first) {
    OrderList orders = two_orders();
    RankedList top = top_products(ORDERS(orders), 2);
    assert_equal(2, top.count);
    assert_equal("ORB-001", top.items[0].key);
    assert_equal(3, top.items[0].amount);
    assert_equal("ORB-006", top.items[1].key);
    assert_equal(2, top.items[1].amount);
}

TEST(test_to_csv_header_first) {
    Row rows[] = {{{"sku", "units"}, {"ORB-001", "3"}, 2}};
    const char* columns[] = {"sku", "units"};
    const char* text = to_csv(rows, COUNT(rows), columns, COUNT(columns));
    assert_equal(0, strncmp(text, "sku,units\n", 10));
}

#include "testkit/check.h"
#include "orbitmart/accounts.h"
#include "orbitmart/billing.h"
#include "orbitmart/reports.h"

/* Behaviour a Cascade breaks: each of these needs both halves of its patch to fail. */
static const char* const ADA = "ada@example.com";

TEST(test_a_gold_customer_pays_ten_percent_less_for_goods) {
    register_user(ADA, "analytic1", "Ada");
    add_points(ADA, 2500);
    Invoice bill = invoice(ADA, cart("ORB-005", 2), "US", NULL);
    assert_equal(bill.subtotal - bill.subtotal / 10, bill.discounted);
}

TEST(test_a_cancelled_order_earns_no_revenue) {
    register_user(ADA, "analytic1", "Ada");
    cancel_order(place_order(ADA, cart("ORB-001", 2), "US", NULL, NULL));
    assert_equal(0, revenue_total(ORDERS(all_orders())));
}

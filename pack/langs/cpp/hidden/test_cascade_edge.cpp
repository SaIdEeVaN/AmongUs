#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"
#include "orbitmart/billing.hpp"
#include "orbitmart/reports.hpp"

using namespace orbitmart;

// Behaviour a Cascade breaks: each of these needs both halves of its patch to fail.
static const std::string ADA = "ada@example.com";

TEST(test_a_gold_customer_pays_ten_percent_less_for_goods) {
    accounts::register_user(ADA, "analytic1", "Ada");
    accounts::add_points(ADA, 2500);
    billing::Invoice bill = billing::invoice(ADA, cart("ORB-005", 2), "US");
    assert_equal(bill.subtotal - bill.subtotal / 10, bill.discounted);
}

TEST(test_a_cancelled_order_earns_no_revenue) {
    accounts::register_user(ADA, "analytic1", "Ada");
    billing::cancel_order(billing::place_order(ADA, cart("ORB-001", 2), "US"));
    assert_equal(0, reports::revenue_total(billing::all_orders()));
}

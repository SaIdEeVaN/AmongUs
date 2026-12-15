#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"
#include "orbitmart/billing.hpp"

using namespace orbitmart;

TEST(test_gold_member_just_under_the_free_shipping_line_pays_shipping) {
    accounts::register_user("ada@example.com", "analytic1", "Ada");
    accounts::add_points("ada@example.com", 2500);
    billing::Invoice bill = billing::invoice("ada@example.com", cart("ORB-002", 2, "ORB-001", 2, "ORB-006", 1), "US");
    assert_equal(7470, bill.discounted);
    assert_equal(1199, bill.shipping);
}

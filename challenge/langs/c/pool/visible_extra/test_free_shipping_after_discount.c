#include "testkit/check.h"
#include "orbitmart/accounts.h"
#include "orbitmart/billing.h"

TEST(test_gold_member_just_under_the_free_shipping_line_pays_shipping) {
    register_user("ada@example.com", "analytic1", "Ada");
    add_points("ada@example.com", 2500);
    Invoice bill = invoice("ada@example.com", cart("ORB-002", 2, "ORB-001", 2, "ORB-006", 1), "US", NULL);
    assert_equal(7470, bill.discounted);
    assert_equal(1199, bill.shipping);
}

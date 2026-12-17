#include "testkit/check.h"
#include "orbitmart/inventory.h"

TEST(test_nothing_is_low_on_a_fresh_shelf) {
    assert_equal(0, (low_stock()).count);
}

TEST(test_a_nearly_sold_out_item_is_flagged) {
    reserve("ORB-004", 2);
    assert_strings(low_stock(), "ORB-004");
}

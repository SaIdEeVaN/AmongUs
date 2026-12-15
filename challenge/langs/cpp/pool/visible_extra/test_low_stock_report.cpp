#include "testkit/check.hpp"
#include "orbitmart/inventory.hpp"

using namespace orbitmart;

TEST(test_nothing_is_low_on_a_fresh_shelf) {
    assert_true((inventory::low_stock()).empty());
}

TEST(test_a_nearly_sold_out_item_is_flagged) {
    inventory::reserve("ORB-004", 2);
    assert_equal({"ORB-004"}, inventory::low_stock());
}

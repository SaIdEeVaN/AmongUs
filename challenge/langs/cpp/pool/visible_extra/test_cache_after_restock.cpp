#include "testkit/check.hpp"
#include "orbitmart/inventory.hpp"

using namespace orbitmart;

TEST(test_cached_availability_follows_restocking) {
    assert_equal(12, inventory::cached_available("ORB-002"));
    inventory::add_stock("ORB-002", 8);
    assert_equal(20, inventory::cached_available("ORB-002"));
}

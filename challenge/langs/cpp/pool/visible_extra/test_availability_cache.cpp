#include "testkit/check.hpp"
#include "orbitmart/inventory.hpp"

using namespace orbitmart;

TEST(test_cached_availability_follows_reservations) {
    assert_equal(30, inventory::cached_available("ORB-003"));
    inventory::reserve("ORB-003", 10);
    assert_equal(20, inventory::cached_available("ORB-003"));
}

#include "testkit/check.h"
#include "orbitmart/inventory.h"

TEST(test_cached_availability_follows_reservations) {
    assert_equal(30, cached_available("ORB-003"));
    reserve("ORB-003", 10);
    assert_equal(20, cached_available("ORB-003"));
}

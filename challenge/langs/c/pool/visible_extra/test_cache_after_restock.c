#include "testkit/check.h"
#include "orbitmart/inventory.h"

TEST(test_cached_availability_follows_restocking) {
    assert_equal(12, cached_available("ORB-002"));
    add_stock("ORB-002", 8);
    assert_equal(20, cached_available("ORB-002"));
}

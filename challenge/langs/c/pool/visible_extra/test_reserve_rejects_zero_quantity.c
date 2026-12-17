#include "testkit/check.h"
#include "orbitmart/inventory.h"

TEST(test_reserving_nothing_is_an_error) {
    assert_fails(reserve("ORB-001", 0));
}

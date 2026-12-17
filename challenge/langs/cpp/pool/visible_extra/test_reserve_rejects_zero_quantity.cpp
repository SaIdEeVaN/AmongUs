#include "testkit/check.hpp"
#include "orbitmart/inventory.hpp"

using namespace orbitmart;

TEST(test_reserving_nothing_is_an_error) {
    assert_throws<std::invalid_argument>([&] { inventory::reserve("ORB-001", 0); });
}

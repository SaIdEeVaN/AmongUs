#include "testkit/check.hpp"
#include "orbitmart/billing.hpp"

using namespace orbitmart;

TEST(test_split_a_hundred_cents_three_ways) {
    assert_equal({34, 33, 33}, billing::split_payment(100, 3));
}

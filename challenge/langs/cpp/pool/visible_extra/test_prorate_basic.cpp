#include "testkit/check.hpp"
#include "orbitmart/billing.hpp"

using namespace orbitmart;

TEST(test_prorate_charges_for_the_unused_days) {
    assert_equal(2000, billing::prorate(3000, 10, 30));
}

#include "testkit/check.h"
#include "orbitmart/billing.h"

TEST(test_prorate_charges_for_the_unused_days) {
    assert_equal(2000, prorate(3000, 10, 30));
}

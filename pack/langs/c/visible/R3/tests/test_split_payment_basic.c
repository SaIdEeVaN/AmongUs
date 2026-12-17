#include "testkit/check.h"
#include "orbitmart/billing.h"

TEST(test_split_a_hundred_cents_three_ways) {
    assert_ints(split_payment(100, 3), 34, 33, 33);
}

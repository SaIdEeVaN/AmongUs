#include "testkit/check.h"
#include "orbitmart/billing.h"

TEST(test_tax_on_two_fifty_rounds_up) {
    assert_equal(18, tax_for(250, "US"));
}

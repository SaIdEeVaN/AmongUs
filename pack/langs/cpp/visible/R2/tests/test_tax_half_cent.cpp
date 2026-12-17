#include "testkit/check.hpp"
#include "orbitmart/billing.hpp"

using namespace orbitmart;

TEST(test_tax_on_two_fifty_rounds_up) {
    assert_equal(18, billing::tax_for(250, "US"));
}

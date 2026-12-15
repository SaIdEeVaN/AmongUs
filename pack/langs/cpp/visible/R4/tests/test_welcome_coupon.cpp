#include "testkit/check.hpp"
#include "orbitmart/billing.hpp"

using namespace orbitmart;

TEST(test_welcome_coupon_takes_ten_percent) {
    assert_equal(1000, billing::coupon_discount(10000, "WELCOME10"));
}

#include "testkit/check.h"
#include "orbitmart/billing.h"

TEST(test_welcome_coupon_takes_ten_percent) {
    assert_equal(1000, coupon_discount(10000, "WELCOME10"));
}

#include "testkit/check.hpp"
#include "orbitmart/shipping.hpp"

using namespace orbitmart;

TEST(test_eu_parcels_take_six_business_days) {
    assert_equal(date(2026, 3, 12), shipping::estimate_delivery(utc(2026, 3, 4, 10, 0), "EU"));
}

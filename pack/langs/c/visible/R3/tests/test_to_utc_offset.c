#include "testkit/check.h"
#include "orbitmart/accounts.h"

TEST(test_india_time_converts_to_utc) {
    assert_equal(utc(2026, 2, 28, 20, 0), to_utc(at(2026, 3, 1, 1, 30, offset(5, 30))));
}

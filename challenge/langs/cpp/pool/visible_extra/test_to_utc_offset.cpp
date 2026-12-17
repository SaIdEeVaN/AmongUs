#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"

using namespace orbitmart;

TEST(test_india_time_converts_to_utc) {
    assert_equal(utc(2026, 2, 28, 20, 0), accounts::to_utc(at(2026, 3, 1, 1, 30, offset(5, 30))));
}

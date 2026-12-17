#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"

using namespace orbitmart;

TEST(test_session_ends_after_thirty_minutes) {
    calendar::DateTime start = utc(2026, 3, 4, 9, 0);
    assert_false(accounts::session_valid(start, start.plus_minutes(30)));
}

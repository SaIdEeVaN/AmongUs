#include "testkit/check.h"
#include "orbitmart/accounts.h"

TEST(test_session_ends_after_thirty_minutes) {
    DateTime start = utc(2026, 3, 4, 9, 0);
    assert_false(session_valid(start, datetime_plus_minutes(start, 30)));
}

#include "testkit/check.h"
#include "orbitmart/reports.h"

TEST(test_december_ends_on_the_first_of_january) {
    assert_equal(date(2027, 1, 1), month_range(2026, 12).end);
}

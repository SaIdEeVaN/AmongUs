#include "testkit/check.hpp"
#include "orbitmart/reports.hpp"

using namespace orbitmart;

TEST(test_december_ends_on_the_first_of_january) {
    assert_equal(date(2027, 1, 1), reports::month_range(2026, 12).end);
}

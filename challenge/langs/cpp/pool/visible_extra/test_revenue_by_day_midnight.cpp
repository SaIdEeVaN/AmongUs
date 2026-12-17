#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"
#include "orbitmart/billing.hpp"
#include "orbitmart/reports.hpp"

using namespace orbitmart;

TEST(test_late_evening_orders_count_on_the_next_utc_day) {
    accounts::register_user("ada@example.com", "analytic1", "Ada");
    billing::place_order("ada@example.com", cart("ORB-001", 1), "US", std::nullopt, at(2026, 3, 2, 22, 0, offset(-5, 0))); // 03:00 UTC on the 3rd
    assert_equal({"2026-03-03"}, keys(reports::revenue_by_day(billing::all_orders())));
}

#include "testkit/check.h"
#include "orbitmart/accounts.h"
#include "orbitmart/billing.h"
#include "orbitmart/reports.h"

TEST(test_late_evening_orders_count_on_the_next_utc_day) {
    register_user("ada@example.com", "analytic1", "Ada");
    place_order("ada@example.com", cart("ORB-001", 1), "US", NULL, when(at(2026, 3, 2, 22, 0, offset(-5, 0))));  /* 03:00 UTC on the 3rd */
    OrderList orders = all_orders();
    DayTotals days = revenue_by_day(ORDERS(orders));
    assert_equal(1, days.count);
    assert_equal("2026-03-03", days.items[0].day);
}

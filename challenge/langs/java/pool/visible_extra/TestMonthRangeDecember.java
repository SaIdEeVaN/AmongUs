import static testkit.Check.*;

import orbitmart.Reports;

public class TestMonthRangeDecember {
    public static void test_december_ends_on_the_first_of_january() {
        assertEquals(date(2027, 1, 1), Reports.monthRange(2026, 12).end());
    }
}

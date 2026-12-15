import static testkit.Check.*;

import orbitmart.Accounts;

public class TestToUtcOffset {
    public static void test_india_time_converts_to_utc() {
        assertEquals(utc(2026, 2, 28, 20, 0), Accounts.toUtc(at(2026, 3, 1, 1, 30, offset(5, 30))));
    }
}

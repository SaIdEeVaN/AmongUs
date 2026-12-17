import static testkit.Check.*;

import orbitmart.Accounts;

public class TestTierBoundary500 {
    public static void test_silver_starts_at_500_points() {
        assertEquals("silver", Accounts.tierForPoints(500));
    }
}

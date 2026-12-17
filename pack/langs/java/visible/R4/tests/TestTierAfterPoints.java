import static testkit.Check.*;

import orbitmart.Accounts;

public class TestTierAfterPoints {
    public static void test_tier_follows_new_points() {
        Accounts.register("ada@example.com", "analytic1", "Ada");
        assertEquals("bronze", Accounts.tierOf("ada@example.com"));
        Accounts.addPoints("ada@example.com", 500);
        assertEquals("silver", Accounts.tierOf("ada@example.com"));
    }
}

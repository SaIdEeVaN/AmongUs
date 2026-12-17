import static testkit.Check.*;

import orbitmart.Accounts;

public class TestAccountsBasic {
    public static void test_register_and_login() {
        Accounts.register("ada@example.com", "analytic1", "Ada Lovelace");
        assertTrue(Accounts.login("ada@example.com", "analytic1"));
        assertFalse(Accounts.login("ada@example.com", "wrongpass1"));
    }

    public static void test_register_rejects_bad_email() {
        assertThrows(IllegalArgumentException.class, () -> Accounts.register("not-an-email", "analytic1", "Ada"));
    }

    public static void test_register_rejects_weak_password() {
        assertThrows(IllegalArgumentException.class, () -> Accounts.register("ada@example.com", "short", "Ada"));
    }

    public static void test_loyalty_tier_by_points() {
        assertEquals("bronze", Accounts.tierForPoints(0));
        assertEquals("silver", Accounts.tierForPoints(700));
        assertEquals("gold", Accounts.tierForPoints(3000));
    }

    public static void test_account_locks_after_three_bad_logins() {
        Accounts.register("bob@example.com", "builder123", "Bob");
        for (int attempt = 0; attempt < 3; attempt++) {
            Accounts.login("bob@example.com", "nope");
        }
        assertFalse(Accounts.login("bob@example.com", "builder123"));
    }
}

import static testkit.Check.*;

import java.time.OffsetDateTime;
import orbitmart.Accounts;

public class TestAccountsEdge {
    static final String ADA = "ada@example.com";

    static String makeUser(String email) {
        Accounts.register(email, "analytic1", "ada lovelace");
        return email;
    }

    static String makeUser() {
        return makeUser(ADA);
    }

    public static void test_password_rejects_seven_chars() {
        assertFalse(Accounts.validPassword("abcdef1"));
    }

    public static void test_password_accepts_exactly_eight_chars() {
        assertTrue(Accounts.validPassword("abcdefg1"));
    }

    public static void test_password_requires_a_digit() {
        assertFalse(Accounts.validPassword("abcdefghij"));
    }

    public static void test_duplicate_email_rejected() {
        makeUser();
        assertThrows(IllegalArgumentException.class, () -> makeUser());
    }

    public static void test_duplicate_email_is_case_insensitive() {
        makeUser("Ada@Example.com");
        assertThrows(IllegalArgumentException.class, () -> makeUser("ada@example.com"));
    }

    public static void test_email_whitespace_is_stripped() {
        makeUser("  ada@example.com ");
        assertTrue(Accounts.login("ada@example.com", "analytic1"));
    }

    public static void test_third_failed_login_locks_the_account() {
        makeUser();
        for (int attempt = 0; attempt < 3; attempt++) {
            Accounts.login(ADA, "bad-password1");
        }
        assertTrue(Accounts.getUser(ADA).locked);
    }

    public static void test_two_failed_logins_do_not_lock() {
        makeUser();
        Accounts.login(ADA, "bad-password1");
        Accounts.login(ADA, "bad-password2");
        assertTrue(Accounts.login(ADA, "analytic1"));
    }

    public static void test_successful_login_resets_the_failure_counter() {
        makeUser();
        Accounts.login(ADA, "bad-password1");
        Accounts.login(ADA, "bad-password2");
        assertTrue(Accounts.login(ADA, "analytic1"));
        Accounts.login(ADA, "bad-password3");
        Accounts.login(ADA, "bad-password4");
        assertTrue(Accounts.login(ADA, "analytic1"));
    }

    public static void test_unlock_clears_the_failure_counter() {
        makeUser();
        for (int attempt = 0; attempt < 3; attempt++) {
            Accounts.login(ADA, "bad-password1");
        }
        Accounts.unlock(ADA);
        Accounts.login(ADA, "bad-password2");
        assertTrue(Accounts.login(ADA, "analytic1"));
    }

    public static void test_silver_starts_at_five_hundred_points() {
        assertEquals("bronze", Accounts.tierForPoints(499));
        assertEquals("silver", Accounts.tierForPoints(500));
    }

    public static void test_gold_starts_at_two_thousand_points() {
        assertEquals("silver", Accounts.tierForPoints(1999));
        assertEquals("gold", Accounts.tierForPoints(2000));
    }

    public static void test_add_points_rejects_negative() {
        makeUser();
        assertThrows(IllegalArgumentException.class, () -> Accounts.addPoints(ADA, -1));
    }

    public static void test_points_to_next_tier() {
        assertEquals(500, Accounts.pointsToNextTier(0));
        assertEquals(1, Accounts.pointsToNextTier(499));
        assertEquals(1500, Accounts.pointsToNextTier(500));
        assertEquals(0, Accounts.pointsToNextTier(2000));
    }

    public static void test_discount_percent_follows_the_tier() {
        makeUser();
        assertEquals(0, Accounts.discountPercent(ADA));
        Accounts.addPoints(ADA, 500);
        assertEquals(5, Accounts.discountPercent(ADA));
        Accounts.addPoints(ADA, 1500);
        assertEquals(10, Accounts.discountPercent(ADA));
    }

    public static void test_session_lasts_thirty_minutes() {
        OffsetDateTime start = utc(2026, 3, 4, 9, 0);
        assertEquals(start.plusMinutes(30), Accounts.sessionExpiresAt(start));
    }

    public static void test_session_is_invalid_at_the_exact_expiry() {
        OffsetDateTime start = utc(2026, 3, 4, 9, 0);
        OffsetDateTime expiry = Accounts.sessionExpiresAt(start);
        assertTrue(Accounts.sessionValid(start, expiry.minusSeconds(1)));
        assertFalse(Accounts.sessionValid(start, expiry));
    }

    public static void test_to_utc_converts_the_offset() {
        OffsetDateTime moment = at(2026, 3, 1, 1, 30, offset(5, 30));
        assertEquals(utc(2026, 2, 28, 20, 0), Accounts.toUtc(moment));
    }

    public static void test_to_utc_rejects_naive_datetimes() {
        assertThrows(IllegalArgumentException.class, () -> Accounts.toUtc(local(2026, 3, 1, 1, 30)));
    }

    public static void test_mask_email_keeps_only_the_first_letter() {
        assertEquals("a****@example.com", Accounts.maskEmail("Alice@Example.com"));
    }

    public static void test_display_name_capitalizes_each_word() {
        makeUser();
        assertEquals("Ada Lovelace", Accounts.displayName(ADA));
    }

    public static void test_tier_updates_after_earning_points() {
        makeUser();
        assertEquals("bronze", Accounts.tierOf(ADA));
        Accounts.addPoints(ADA, 500);
        assertEquals("silver", Accounts.tierOf(ADA));
    }
}

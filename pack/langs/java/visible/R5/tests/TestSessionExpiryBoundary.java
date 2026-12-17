import static testkit.Check.*;

import java.time.OffsetDateTime;
import orbitmart.Accounts;

public class TestSessionExpiryBoundary {
    public static void test_session_ends_after_thirty_minutes() {
        OffsetDateTime start = utc(2026, 3, 4, 9, 0);
        assertFalse(Accounts.sessionValid(start, start.plusMinutes(30)));
    }
}

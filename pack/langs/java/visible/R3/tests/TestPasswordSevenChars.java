import static testkit.Check.*;

import orbitmart.Accounts;

public class TestPasswordSevenChars {
    public static void test_seven_character_password_is_too_short() {
        assertFalse(Accounts.validPassword("abcdef1"));
    }
}

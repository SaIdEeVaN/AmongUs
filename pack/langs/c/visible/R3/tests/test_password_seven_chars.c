#include "testkit/check.h"
#include "orbitmart/accounts.h"

TEST(test_seven_character_password_is_too_short) {
    assert_false(valid_password("abcdef1"));
}

#include "testkit/check.hpp"
#include "orbitmart/accounts.hpp"

using namespace orbitmart;

TEST(test_seven_character_password_is_too_short) {
    assert_false(accounts::valid_password("abcdef1"));
}

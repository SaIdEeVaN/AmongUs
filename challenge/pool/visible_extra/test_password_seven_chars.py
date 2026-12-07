from orbitmart import accounts


def test_seven_character_password_is_too_short():
    assert accounts.valid_password("abcdef1") is False

from orbitmart import accounts


def test_tier_follows_new_points():
    accounts.register("ada@example.com", "analytic1", "Ada")
    assert accounts.tier_of("ada@example.com") == "bronze"
    accounts.add_points("ada@example.com", 500)
    assert accounts.tier_of("ada@example.com") == "silver"

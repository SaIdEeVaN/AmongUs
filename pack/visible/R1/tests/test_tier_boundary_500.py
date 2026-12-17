from orbitmart import accounts


def test_silver_starts_at_500_points():
    assert accounts.tier_for_points(500) == "silver"

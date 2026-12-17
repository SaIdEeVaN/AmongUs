from orbitmart import shipping


def test_eu_rate_rounds_half_cents_up():
    assert shipping.quote({"ORB-003": 1}, "EU", 800) == 749

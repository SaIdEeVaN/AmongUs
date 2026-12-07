from orbitmart import shipping


def test_shipping_is_free_at_exactly_75_dollars():
    assert shipping.quote({"ORB-001": 1}, "US", 7500) == 0

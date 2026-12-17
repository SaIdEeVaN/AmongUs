from orbitmart import billing


def test_split_a_hundred_cents_three_ways():
    assert billing.split_payment(100, 3) == [34, 33, 33]

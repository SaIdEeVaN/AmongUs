from orbitmart import billing


def test_prorate_charges_for_the_unused_days():
    assert billing.prorate(3000, 10, 30) == 2000

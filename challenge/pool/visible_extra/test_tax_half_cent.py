from orbitmart import billing


def test_tax_on_two_fifty_rounds_up():
    assert billing.tax_for(250, "US") == 18

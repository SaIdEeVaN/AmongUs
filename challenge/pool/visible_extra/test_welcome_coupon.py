from orbitmart import billing


def test_welcome_coupon_takes_ten_percent():
    assert billing.coupon_discount(10000, "WELCOME10") == 1000

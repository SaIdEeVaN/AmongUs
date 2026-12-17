from orbitmart import shipping


def test_base_cost_mid_band():
    assert shipping.base_cost(800) == 799


def test_cart_weight():
    assert shipping.cart_weight({"ORB-001": 2, "ORB-003": 1}) == 1000


def test_quote_us_small_cart():
    assert shipping.quote({"ORB-001": 1}, "US", 1200) == 499


def test_free_shipping_over_threshold():
    assert shipping.quote({"ORB-004": 1}, "US", 9000) == 0


def test_valid_zip_us():
    assert shipping.valid_zip("62704", "US") is True
    assert shipping.valid_zip("6270", "US") is False

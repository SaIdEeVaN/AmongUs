from orbitmart import accounts, billing, inventory


def test_line_total():
    assert billing.line_total(1200, 3) == 3600


def test_format_money():
    assert billing.format_money(1205) == "$12.05"
    assert billing.format_money(-5) == "-$0.05"


def test_invoice_us_basic():
    accounts.register("ada@example.com", "analytic1", "Ada")
    bill = billing.invoice("ada@example.com", {"ORB-001": 2, "ORB-003": 1}, "US")
    assert bill["subtotal"] == 3200
    assert bill["shipping"] == 799
    assert bill["tax"] == 224
    assert bill["total"] == 4223


def test_place_order_takes_stock_and_awards_points():
    accounts.register("ada@example.com", "analytic1", "Ada")
    order_id = billing.place_order("ada@example.com", {"ORB-001": 2}, "US")
    assert billing.get_order(order_id)["status"] == "paid"
    assert inventory.on_hand("ORB-001") == 18
    assert accounts.get_user("ada@example.com")["points"] == 33

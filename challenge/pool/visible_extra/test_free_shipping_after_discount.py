from orbitmart import accounts, billing


def test_gold_member_just_under_the_free_shipping_line_pays_shipping():
    accounts.register("ada@example.com", "analytic1", "Ada")
    accounts.add_points("ada@example.com", 2500)
    bill = billing.invoice("ada@example.com", {"ORB-002": 2, "ORB-001": 2, "ORB-006": 1}, "US")
    assert bill["discounted"] == 7470
    assert bill["shipping"] == 1199

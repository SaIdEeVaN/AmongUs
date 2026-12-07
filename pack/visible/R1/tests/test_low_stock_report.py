from orbitmart import inventory


def test_nothing_is_low_on_a_fresh_shelf():
    assert inventory.low_stock() == []


def test_a_nearly_sold_out_item_is_flagged():
    inventory.reserve("ORB-004", 2)
    assert inventory.low_stock() == ["ORB-004"]

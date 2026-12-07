from orbitmart import inventory


def test_reserve_reduces_available():
    assert inventory.available("ORB-001") == 20
    assert inventory.reserve("ORB-001", 5) is True
    assert inventory.available("ORB-001") == 15


def test_reserve_refuses_more_than_available():
    assert inventory.reserve("ORB-004", 7) is False
    assert inventory.reserved("ORB-004") == 0


def test_add_stock():
    assert inventory.add_stock("ORB-002", 3) == 15


def test_valid_sku_format():
    assert inventory.valid_sku("ORB-003") is True
    assert inventory.valid_sku("XYZ-003") is False


def test_catalog_price_and_weight():
    assert inventory.price_of("ORB-001") == 1200
    assert inventory.weight_of("ORB-001") == 350

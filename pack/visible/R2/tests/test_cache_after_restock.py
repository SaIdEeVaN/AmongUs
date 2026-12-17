from orbitmart import inventory


def test_cached_availability_follows_restocking():
    assert inventory.cached_available("ORB-002") == 12
    inventory.add_stock("ORB-002", 8)
    assert inventory.cached_available("ORB-002") == 20

from orbitmart import inventory


def test_cached_availability_follows_reservations():
    assert inventory.cached_available("ORB-003") == 30
    inventory.reserve("ORB-003", 10)
    assert inventory.cached_available("ORB-003") == 20

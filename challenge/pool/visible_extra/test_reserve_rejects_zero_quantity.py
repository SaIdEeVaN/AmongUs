import pytest

from orbitmart import inventory


def test_reserving_nothing_is_an_error():
    with pytest.raises(ValueError):
        inventory.reserve("ORB-001", 0)

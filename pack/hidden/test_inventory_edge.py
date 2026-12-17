import pytest

from orbitmart import inventory


def test_available_is_on_hand_minus_reserved():
    inventory.reserve("ORB-002", 4)
    assert inventory.available("ORB-002") == 8


def test_valid_sku_must_be_in_the_catalog():
    assert inventory.valid_sku("ORB-999") is False


def test_add_stock_rejects_zero():
    with pytest.raises(ValueError):
        inventory.add_stock("ORB-001", 0)


def test_add_stock_rejects_fractions():
    with pytest.raises(ValueError):
        inventory.add_stock("ORB-001", 2.5)


def test_reserve_rejects_zero_quantity():
    with pytest.raises(ValueError):
        inventory.reserve("ORB-001", 0)


def test_reserve_all_remaining_stock():
    assert inventory.reserve("ORB-004", 6) is True
    assert inventory.available("ORB-004") == 0


def test_cached_available_refreshes_after_reserve():
    assert inventory.cached_available("ORB-001") == 20
    inventory.reserve("ORB-001", 5)
    assert inventory.cached_available("ORB-001") == 15


def test_cached_available_refreshes_after_add_stock():
    assert inventory.cached_available("ORB-002") == 12
    inventory.add_stock("ORB-002", 8)
    assert inventory.cached_available("ORB-002") == 20


def test_release_never_goes_negative():
    inventory.release("ORB-001", 5)
    assert inventory.reserved("ORB-001") == 0


def test_commit_reduces_on_hand_and_reserved():
    inventory.reserve("ORB-001", 3)
    inventory.commit("ORB-001", 3)
    assert inventory.on_hand("ORB-001") == 17
    assert inventory.reserved("ORB-001") == 0


def test_commit_requires_a_reservation():
    with pytest.raises(ValueError):
        inventory.commit("ORB-001", 1)


def test_low_stock_includes_the_threshold_itself():
    inventory.reserve("ORB-004", 1)  # 6 on hand -> 5 available
    assert "ORB-004" in inventory.low_stock()


def test_low_stock_ignores_comfortable_stock():
    assert inventory.low_stock() == []


def test_restock_suggestion_tops_up_to_target():
    assert inventory.restock_suggestion("ORB-004") == 19


def test_restock_suggestion_is_never_negative():
    assert inventory.restock_suggestion("ORB-003") == 0


def test_inventory_value_counts_stock_on_hand():
    assert inventory.inventory_value() == 183600
    inventory.reserve("ORB-001", 5)
    assert inventory.inventory_value() == 183600


def test_bulk_adjust_is_all_or_nothing():
    with pytest.raises(ValueError):
        inventory.bulk_adjust({"ORB-001": 5, "ORB-004": -10})
    assert inventory.on_hand("ORB-001") == 20


def test_bulk_adjust_applies_every_delta():
    inventory.bulk_adjust({"ORB-001": 5, "ORB-004": -2})
    assert (inventory.on_hand("ORB-001"), inventory.on_hand("ORB-004")) == (25, 4)


def test_search_is_case_insensitive():
    assert inventory.search("MUG") == ["ORB-001"]


def test_lamp_price():
    assert inventory.price_of("ORB-005") == 3900


def test_backpack_price():
    assert inventory.price_of("ORB-004") == 6400


def test_backpack_weight_is_in_grams():
    assert inventory.weight_of("ORB-004") == 1100


def test_stock_report_shows_available_not_on_hand():
    inventory.reserve("ORB-001", 5)
    row = [r for r in inventory.stock_report() if r["sku"] == "ORB-001"][0]
    assert (row["on_hand"], row["reserved"], row["available"]) == (20, 5, 15)

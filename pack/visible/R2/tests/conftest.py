"""Resets Orbit Mart's in-memory state around every test."""
import importlib

import pytest


@pytest.fixture(autouse=True)
def fresh_state():
    for name in ("accounts", "inventory", "billing"):
        try:
            importlib.import_module("orbitmart." + name).reset()
        except Exception:  # import errors are reported by the tests that need the module
            pass
    yield

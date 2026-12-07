import importlib

import pytest


@pytest.mark.parametrize("name", ["accounts", "inventory", "shipping", "billing", "reports"])
def test_module_imports(name):
    importlib.import_module("orbitmart." + name)

import importlib

MODULES = ["accounts", "inventory", "shipping", "billing", "reports"]


def test_all_modules_import():
    broken = []
    for name in MODULES:
        try:
            importlib.import_module("orbitmart." + name)
        except Exception as error:  # SyntaxError, NameError, ImportError ...
            broken.append("%s: %s" % (name, type(error).__name__))
    assert not broken, "modules that fail to import: " + ", ".join(broken)

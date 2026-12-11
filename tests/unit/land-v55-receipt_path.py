import importlib
import sys

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_receipt_path")


@pytest.mark.parametrize("path, expected", [
    ("validation/jin/x.json", True),
    ("validation/jin/check/r.json", True),
    (".jin/x", True),
    ("pkg/validation/jin/x.json", False),
    ("pkg/.jin/x", False),
    ("validation/jinx/x", False),
    ("src/a.py", False),
])
def test_receipt_path(path, expected):
    assert cl.receipt_path(path) is expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

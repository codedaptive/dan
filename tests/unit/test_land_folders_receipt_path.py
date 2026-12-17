# codechi:test zut
import pytest
from dan.paths.landing import receipt_path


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
    assert receipt_path(path) is expected

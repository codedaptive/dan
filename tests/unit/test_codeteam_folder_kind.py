# codechi:test zut
import pytest

import dan.paths.moves as module


@pytest.mark.parametrize("rel, expected", [
    ("zone/tests/integration/test_a.py", "integration"),
    ("tests/validation/test_x.py", "validation"),
    ("tests/unit/own.py", "unit"),
    ("v2/tests/test_v2.py", None),
    ("zone/tests/integration/validation/t.py", "validation"),
    ("tests/validation/unit/t.py", "unit"),
    ("a/integration.py", None),
    ("a/integration", None),
    ("tests/integrations/t.py", None),
    ("./zone/tests/integration/t.sh", "integration"),
])
def test_folder_kind(rel, expected):
    assert module.folder_kind(rel) == expected

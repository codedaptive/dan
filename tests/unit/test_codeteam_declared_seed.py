import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_declared_seed import declared_seed


@pytest.mark.parametrize("seed,expected", [
    pytest.param({"kind": "function", "path": "A/own.rs"}, True, id="declared"),
    pytest.param({"kind": "module", "path": "A/own.rs"}, False, id="unlisted-kind"),
    pytest.param({"kind": "function", "path": "A/own.rs", "wholeFile": True}, False, id="whole-file"),
    pytest.param({"kind": "function", "path": "A/tests/own.rs"}, False, id="test-path"),
])
def test_declared_seed(seed, expected):
    assert declared_seed(seed, {"function"}, ["tests/"]) is expected

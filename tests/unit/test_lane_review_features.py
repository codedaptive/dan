"""lane_review_features names, in the order given, each work order pending review under another feature."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from lane_review_features import lane_review_features

ROWS = {
    "w1": {"feature": "G", "state": "pending"},
    "w2": {"feature": "H", "state": "pending"},
    "w3": {"feature": "I", "state": "land"},
    "w4": {"feature": "F", "state": "pending"},
    "w5": {"state": "pending"},
}


@pytest.mark.parametrize("wos, feature, expected", [
    (["w2", "w3", "w4", "missing", "w1"], "F", ["w2", "H", "w1", "G"]),
    (["w5"], "F", ["w5", "w5"]),
    (["w5"], "w5", []),
    ([], "F", []),
    (["w3", "w4"], "F", []),
], ids=["ordered", "own-feature", "same-feature", "empty", "none-pending"])
def test_lane_review_features(wos, feature, expected):
    text = lane_review_features(ROWS, wos, feature)
    tokens = text.replace(";", " ").split()
    assert [token for token in tokens if token in {"w1", "w2", "w3", "w4", "w5", "F", "G", "H", "I"}] == expected
    if not expected:
        assert text == ""

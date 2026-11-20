"""lane_review_features names, in the order given, each work order pending review under another feature."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from lane_review_features import lane_review_features

ROWS = {
    "w1": {"feature": "G", "state": "pending"},
    "w2": {"feature": "H", "state": "pending"},
    "w3": {"feature": "I", "state": "land"},
    "w4": {"feature": "F", "state": "pending"},
    "w5": {"state": "pending"},
}


def test_pending_rows_under_other_features_in_wos_order():
    assert lane_review_features(ROWS, ["w2", "w3", "w4", "missing", "w1"], "F") == (
        "; w2 is under review in feature H; w1 is under review in feature G")


def test_row_without_feature_is_its_own_work_order():
    assert lane_review_features(ROWS, ["w5"], "F") == "; w5 is under review in feature w5"
    assert lane_review_features(ROWS, ["w5"], "w5") == ""


def test_nothing_to_name_gives_empty_text():
    assert lane_review_features(ROWS, [], "F") == ""
    assert lane_review_features(ROWS, ["w3", "w4"], "F") == ""

import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_batch_slow_entry import batch_slow_entry


FLAG = {"total_s": 1200, "limit_s": 900, "steps": [
    {"step": "tests B (src/b)", "run_s": 800, "queued_s": 0},
    {"step": "tests A (src/a)", "run_s": 400, "queued_s": 0},
]}


@pytest.mark.parametrize("flag,entries,chosen,resolve", [
    pytest.param(FLAG, [{"wo": "a", "zones": [f"A{i}" for i in range(5)]},
                        {"wo": "b", "zones": ["B", *[f"Z{i}" for i in range(18)]]}],
                 1, True, id="matching-not-first"),
    pytest.param(FLAG, [{"wo": "a", "zones": ["B", *[f"A{i}" for i in range(6)]]},
                        {"wo": "b", "zones": ["B", *[f"Z{i}" for i in range(18)]]}],
                 1, True, id="widest-match"),
    pytest.param(FLAG, [{"wo": "a", "zones": ["A", "B"]}, {"wo": "b", "zones": ["B", "C"]}],
                 0, True, id="equal-width"),
    pytest.param(FLAG, [{"wo": "a", "zones": ["A"]}, {"wo": "b", "zones": ["C", "D"]}],
                 0, True, id="no-match"),
    pytest.param(None, [{"wo": "a", "zones": ["A"]}, {"wo": "b", "zones": ["B"]}],
                 0, False, id="no-flag"),
    pytest.param({"total_s": 901, "limit_s": 900, "steps": []},
                 [{"wo": "a", "zones": ["A"]}, {"wo": "b", "zones": ["B"]}],
                 0, False, id="empty-steps"),
    pytest.param({"total_s": 901, "limit_s": 900},
                 [{"wo": "a", "zones": ["A"]}, {"wo": "b", "zones": ["B"]}],
                 0, False, id="missing-steps"),
])
def test_batch_slow_entry(flag, entries, chosen, resolve):
    owner = Mock(side_effect={"tests B (src/b)": "B", "tests A (src/a)": "A"}.get)
    assert batch_slow_entry(flag, entries, owner) is entries[chosen]
    if not resolve:
        owner.assert_not_called()
    elif chosen == 1 and entries[0]["zones"][0] == "A0":
        owner.assert_called_once_with("tests B (src/b)")

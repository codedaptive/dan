import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_recheck_batch import recheck_batch


@pytest.mark.parametrize("rows, contains_pairs, expected, expected_calls", [
    ([{"M": "old", "done": "t"}, {"M": "new"}, {"M": "new"}], set(), [1, 2], []),
    ([{"M": "a"}, {"M": "b"}, {"M": "c"}], {("c", "a"), ("c", "b")}, [0, 1, 2], "ancestors"),
    ([{"M": "a"}, {"M": "unrelated"}, {"M": "c"}], {("c", "a")}, [0, 2], None),
    ([{"M": "a"}, {"M": "b", "move": True}, {"M": "c", "move": True}], set(), [1], None),
    ([{"done": "t", "move": True}], set(), [], None),
    ([], set(), [], None),
], ids=["equal", "ancestors", "unrelated", "move-first", "done", "empty"])
def test_recheck_batch(rows, contains_pairs, expected, expected_calls):
    calls = []

    def contains(newest, old):
        calls.append((newest, old))
        return (newest, old) in contains_pairs

    assert recheck_batch(rows, contains) == expected
    if expected_calls == "ancestors":
        assert all(newest == "c" and newest != old for newest, old in calls)
    elif expected_calls is not None:
        assert calls == expected_calls

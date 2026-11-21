import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_batch_tree import batch_tree


@pytest.mark.parametrize("entries,conflict,expected,expected_calls", [
    pytest.param([], False, ("base", []), [], id="empty"),
    pytest.param([("first", [("a", "ta"), ("b", "tb")]), ("second", [("c", "tc")])], False,
                 ("m3", ["first", "second"]), [("base", "a", "ta"), ("m1", "b", "tb"), ("m2", "c", "tc")],
                 id="chain"),
    pytest.param([("first", [("a", "ta"), ("b", "tb"), ("never", "tn")]), ("second", [("c", "tc")])], True,
                 ("commit-c", ["second"]), [("merge", "base", "a", "ta"), ("merge", "commit-a", "b", "tb"),
                                              ("conflict", "first", ["bad.py"], "b"), ("merge", "base", "c", "tc")],
                 id="rollback"),
])
def test_batch_tree(entries, conflict, expected, expected_calls):
    calls = []

    def merge(cur, wo, tip):
        calls.append(("merge", cur, wo, tip) if conflict else (cur, wo, tip))
        if conflict:
            return (None, ["bad.py"]) if wo == "b" else (f"commit-{wo}", [])
        return {"a": "m1", "b": "m2", "c": "m3"}[wo], []

    assert batch_tree("base", entries, merge, lambda *args: calls.append(("conflict", *args))) == expected
    assert calls == expected_calls

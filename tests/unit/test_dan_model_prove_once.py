# codechi:test zut
from pathlib import Path

import pytest

from dan.model.prove_once import prove_once


@pytest.mark.parametrize(
    ("exits", "expected_text"),
    [
        ([0], None),
        ([5, 0], None),
        ([5, 5],
         "Work remains in /tmp/wo. Run ccjin prove --level <level> there until it no longer exits 5, then submit again."),
        ([5, 1], None),
    ],
)
def test_prove_once(exits, expected_text):
    worktree = Path("/tmp/wo")
    kwargs = {"level": "zut", "base": "abc"}
    proofs = [{"exit": code, "inventory": None, "answered": 0, "ran": 0, "remaining": 0,
               "tests": [], "refusal": None, "findings": [], "feedback": []} for code in exits]
    calls = []

    def prove(root, **received):
        calls.append((root, received))
        return proofs[len(calls) - 1]

    result, text = prove_once(prove, worktree, **kwargs)

    assert result is proofs[-1]
    assert text == expected_text
    assert calls == [(worktree, kwargs)] * len(exits)

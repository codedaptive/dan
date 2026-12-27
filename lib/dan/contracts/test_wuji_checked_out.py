# codechi:test zit
"""Checked-out base publication contract across Wuji implementations."""
import pytest

from dan.contracts.test_wuji import _refusal
from dan.model.history import Refusal


CHECKED_OUT_VERSION = (1, 4, 0)


@pytest.mark.parametrize("case", ["linked", "root"], ids=["linked", "root"])
def test_checked_out(approved, base_checked_out, case):
    (w, repo, _), (landed, _) = approved
    w.add_evidence(repo, "g7-passed", landed)
    path, resolve, real = base_checked_out(case)
    expected = resolve()
    if real and (version := w.require_version(repo)) < CHECKED_OUT_VERSION:
        pytest.skip(f"ccwuji {'.'.join(map(str, version))} predates the checked-out refusal")
    answer = _refusal(Refusal.CHECKED_OUT, w.publish, repo, push=False)
    assert answer["exit"] == 3
    assert answer["branch"] == "main"
    assert answer["checked_out"] == [str(path)]
    assert answer["pushed"] is False
    assert "worktree" not in answer
    assert resolve() == expected

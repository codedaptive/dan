from pathlib import Path

import pytest

from dan.adapters.hotfix_tested import HotfixTested
from dan.fakes.clock import FakeClock
from dan.fakes.wuji import FakeWuji


@pytest.mark.parametrize("evidence,expected", [
    pytest.param(("hotfix-tested",), True, id="hotfix-tested"),
    pytest.param(("approval",), False, id="approval-only"),
    pytest.param((), False, id="no-evidence"),
    pytest.param(("approval", "hotfix-tested"), True, id="multiple-evidence"),
])
def test_hotfix_tested(evidence, expected):
    repo = Path("repo")
    wuji = FakeWuji(FakeClock(), {"a/file": "base"})
    commit = wuji.origin
    for name in evidence:
        wuji.add_evidence(repo, name, commit)

    assert HotfixTested(wuji).hotfix_tested(repo, commit) is expected

import pytest

from dan.contracts.test_wuji import _save


@pytest.fixture
def evidence_commit(configured):
    w, repo, _ = configured
    joined = w.join(_save(configured, "evidence"))["to"]
    commit = w.squash(repo, "a")["commit"]
    assert joined != commit
    w.add_evidence(repo, "approval", joined)
    return w, repo, commit

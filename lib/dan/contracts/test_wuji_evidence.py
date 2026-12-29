# codechi:test zit
import pytest

@pytest.mark.parametrize(
    ("recorded", "expected"),
    [(False, frozenset()), (True, frozenset({"g7-passed"}))],
    ids=["absent", "recorded"],
)
def test_evidence_names(evidence_commit, recorded, expected):
    w, repo, commit = evidence_commit
    if recorded:
        w.add_evidence(repo, "g7-passed", commit)
    names = w.evidence_names(repo, commit)
    assert isinstance(names, frozenset)
    assert names == expected

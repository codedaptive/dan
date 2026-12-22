# codechi:test zut
import pytest

from dan.model.errors import JinError


def test_batch():
    from dan.jin.proof import read_proof

    batch = {"exit": 5, "inventory": 1, "answered": 0, "ran": 0, "remaining": 1, "tests": [], "refusal": None,
                 "findings": ["gap"], "feedback": [{"kind": "deep", "recommendation": None}]}
    assert read_proof(batch) == batch
    for invalid in (batch | {"exit": 2}, batch | {"exit": 0}, batch | {"tests": [{}]}):
        with pytest.raises(JinError):
            read_proof(invalid)


@pytest.mark.parametrize("path,landing,expected", [
    ("/team/wo/app/r", "1", "zut"), ("/team/zwt/app", "1", "zit"),
    ("/team/jj-integration", "", "rit"), ("/team/land/itest", "1", "rit"),
])
def test_worktree_level(path, landing, expected):
    from dan.jin.argv import proof_level

    assert proof_level(path, {"CODETEAM_LANDING": landing}) == expected


@pytest.mark.parametrize("refusal,expected", [
    ("Declare tests", "Declare tests"),
    ({"message": "bad tests", "files": ["a.py", "b.py"]}, "bad tests (files: a.py, b.py)"),
    ({"message": "bad tests"}, "bad tests"),
    ({"message": ""}, None),
    ({"message": "bad tests", "files": ["a.py", 3]}, "bad tests"),
    (None, None),
])
def test_refusal_text(refusal, expected):
    from dan.jin.refusal_text import refusal_text

    assert refusal_text(refusal) == expected

# codechi:test zut
import pytest

from dan.model.errors import JinError


def test_batch():
    from dan.jin.proof import read_proof

    batch = {"exit": 5, "inventory": 1, "answered": 0, "ran": 0, "remaining": 1, "tests": [], "refusal": None,
                 "findings": ["gap"], "feedback": [{"kind": "deep", "recommendation": None}]}
    row = {"test": "t", "result_id": None, "outcome": "passed", "answered": False, "disputed": False, "seconds": 0.5}
    null_id = {"exit": 0, "inventory": 1, "answered": 0, "ran": 1, "remaining": 0, "refusal": None,
               "findings": [], "feedback": [], "tests": [row]}
    untracked = {"reason": "untracked", "path": "src/new.py"}
    failed = null_id | {"exit": 1, "tests": [row | {"outcome": "fail", "not_kept": untracked}]}
    passed = null_id | {"tests": [row | {"outcome": "pass", "not_kept": {"reason": "changed", "path": "a.py"}}]}
    skip = row | {"test": "t_skip", "outcome": "skipped", "seconds": None}
    skipped = null_id | {"ran": 0, "skipped": ["t_skip"], "tests": [skip]}
    fail_and_skip = skipped | {"exit": 1, "inventory": 2, "ran": 1,
                               "tests": [row | {"result_id": "r1", "outcome": "fail"}, skip]}
    for valid in (batch, null_id, failed, passed, skipped, fail_and_skip):
        assert read_proof(valid) == valid
    assert read_proof(failed)["tests"][0]["outcome"] == "fail"
    assert read_proof(failed)["tests"][0]["not_kept"] == {"reason": "untracked", "path": "src/new.py"}
    malformed = [{"reason": "lost", "path": "a.py"}, {"reason": "changed", "path": None}, {"reason": "changed"},
                 "untracked", None]
    for invalid in (batch | {"exit": 2}, batch | {"exit": 0}, batch | {"tests": [{}]},
                    *(failed | {"tests": [row | {"outcome": "fail", "not_kept": bad}]} for bad in malformed)):
        with pytest.raises(JinError):
            read_proof(invalid)


@pytest.mark.parametrize("path,landing,expected", [
    ("/team/wo/app/r", "1", "zut"), ("/team/zwt/app", "1", "zit"),
    ("/team/jj-integration", "", "rit"), ("/team/land/itest", "1", "rit"),
])
def test_worktree_level(path, landing, expected):
    from dan.jin.argv import proof_level

    assert proof_level(path, {"CODETEAM_LANDING": landing}) == expected

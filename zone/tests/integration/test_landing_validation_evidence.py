# codechi:test zit
"""Stage 7 evidence and ancestry gates."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.validation.history import landed_hashes, stage6_passed
from dan.landing.validation.promotion import closing_commit, unfixed_failures
from dan.landing.validation.target import PromotionRefused, ancestry
from dan.landing.validation import history as validation_history
from dan.landing.validation import promotion as validation_promotion
from dan.landing.validation import target as validation_target
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs

C = "0123456789abcdef"


def row(commit=C, result="pass", tests=None, platform=None):
    data = {"time": "now", "commit": commit, "result": result, "seconds": 1,
            "tests": tests if tests is not None else [{"name": "suite", "result": "pass", "seconds": 1}]}
    if platform is not None:
        data["platform"] = platform
    return data


@pytest.mark.parametrize("rows,expected", [
    pytest.param([row(result="fail"), row(commit="other"), row()], True, id="latest_pass"),
    pytest.param([row(), row(commit="other"), row(result="fail")], False, id="latest_fail"),
    pytest.param([row(commit="other")], False, id="missing_commit"),
    pytest.param([row(platform="macos"), row(result="fail", platform="windows")], False, id="mac_pass_windows_fail"),
    pytest.param([row(result="fail", platform="windows"), row(platform="macos")], False, id="windows_fail_then_mac_pass"),
    pytest.param([row(platform="macos"), row(platform="windows")], True, id="both_pass"),
    pytest.param([row(result="fail", platform="windows"), row(platform="macos"), row(platform="windows")], True,
                 id="windows_fail_then_windows_pass_with_mac_pass"),
    pytest.param([row(result="fail"), row(platform="macos")], True, id="unkeyed_fail_then_macos_pass"),
    *[pytest.param([row(tests=[{"name": "one", "result": "pass"}, {"name": "two", "result": result}])], False,
                   id=f"test_{result}") for result in ("fail", "hung", "error")],
    *[pytest.param([row(result=result)], False, id=f"run_{result}") for result in ("fail", "hung", "error")],
])
def test_stage6_passed(rows, expected):
    assert stage6_passed(rows, C) is expected


C0 = "1111111111111111111111111111111111111111"
H1 = "2222222222222222222222222222222222222222"
C2 = "3333333333333333333333333333333333333333"


def chain_ancestor(a, b):
    chain = [C0, H1, C, C2]
    return a in chain and b in chain and chain.index(a) <= chain.index(b)


def test_landed_hashes_includes_every_member_and_skips_promotions():
    rows = [{"hash": H1, "wos": ["w1", "w-other"]}, {"promote": C, "to": "main"}, {"hash": C2, "wos": ["w2"]}]
    ports = validation_inputs(read_landing_rows=lambda team: rows)
    assert landed_hashes(ports, object()) == {"w1": H1, "w-other": H1, "w2": C2}


def test_closing_commit():
    preferred = {"fixed_by": "w2", "closed_at": C, "reason": "passes at M 0123456789"}
    cases = [
        ("fixed_by", preferred, {"w2": C2}, C2),
        ("unknown_fixed_by", preferred, {}, None),
        ("recorded", {"fixed_by": None, "closed_at": C}, {}, C),
        ("legacy_validation", {"reason": "passes in validation at C 0123456789"}, {}, "0123456789"),
        ("legacy_recheck", {"reason": "passes at M 0123456789"}, {}, "0123456789"),
        ("other_reason", {"reason": "other"}, {}, None),
    ]
    failed = []
    for row_id, finding, landed, expected in cases:
        try:
            assert closing_commit(finding, landed) == expected
        except (Exception, SystemExit) as exc:
            failed.append(row_id)
            print(f"  FAIL {row_id}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS {row_id}")
    assert not failed, f"failed rows: {', '.join(failed)}"


def test_unfixed_failures():
    stage5 = {"id": "feat#1", "state": "closed", "test": "a", "Ms": [H1], "wos": ["w1"], "fixed_by": "w2"}
    cases = [
        ("stage5_fix_after", [stage5], {"w1": H1, "w2": C2}, ["feat#1"]),
        ("stage5_fix_in_candidate", [stage5], {"w1": C0, "w2": H1}, []),
        ("failure_after_candidate", [{"id": "feat#1", "test": "a", "state": "closed", "Ms": [C2],
                                      "fixed_by": "w2"}], {"w2": C2}, []),
        ("validation_closed_by_candidate", [{"id": "validation#1", "state": "closed", "test": "a",
                                             "commits": [C0], "closed_at": C}], {}, []),
        ("validation_closed_later", [{"id": "validation#1", "state": "closed", "test": "a",
                                      "commits": [C0], "closed_at": C2}], {}, ["validation#1"]),
        ("recheck_closed_later", [{"id": "feat#2", "state": "closed", "test": "a", "Ms": [H1],
                                   "closed_at": C2}], {}, ["feat#2"]),
        ("no_defect_evidence", [{"id": "open#1", "state": "open", "wos": ["w1"]},
                                {"id": "drop#1", "state": "dropped", "wos": ["w1"]},
                                {"id": "empty#1", "state": "closed"}], {"w1": H1}, []),
        ("unknown_fix", [{"id": "feat#1", "test": "a", "Ms": [H1], "state": "closed", "wos": ["w1"],
                          "fixed_by": "missing"}], {"w1": H1}, ["feat#1"]),
        ("review_without_test", [{"id": "feat#1", "state": "closed", "wos": ["missing"], "closed_at": C2}], {}, []),
    ]
    failed = []
    for row_id, findings, landed, expected in cases:
        try:
            assert unfixed_failures(C, findings, landed, chain_ancestor) == expected
        except (Exception, SystemExit) as exc:
            failed.append(row_id)
            print(f"  FAIL {row_id}: {type(exc).__name__}: {exc}")
        else:
            print(f"  PASS {row_id}")
    assert not failed, f"failed rows: {', '.join(failed)}"


def test_ancestry_git_error_refuses_promotion():
    ports = validation_inputs(git=Mock(return_value=SimpleNamespace(returncode=128)))
    team = SimpleNamespace(repo=ports.root)
    with pytest.raises(PromotionRefused) as exc:
        ancestry(ports, team)(C0, C)
    assert C0 in str(exc.value) and C in str(exc.value)
    ports.git.assert_called_once_with(team.repo, "merge-base", "--is-ancestor", C0, C, check=False)


def test_ancestry_caches_yes_and_no():
    ports = validation_inputs(git=Mock(side_effect=[SimpleNamespace(returncode=0), SimpleNamespace(returncode=1)]))
    ancestor = ancestry(ports, SimpleNamespace(repo=ports.root))
    assert ancestor(C0, C) is True
    assert ancestor(C0, C) is True
    assert ancestor(C2, C) is False
    assert ancestor(C2, C) is False
    assert ports.git.call_count == 2


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation_history, 'read_landing_rows')
    isolate(monkeypatch, validation_promotion, 'git', 'now', 'read_landing_rows')
    isolate(monkeypatch, validation_target, 'git')

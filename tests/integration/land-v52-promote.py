#!/opt/homebrew/bin/python3 -u
"""Stage 7 joins validation records, real landing locks and runner bookkeeping.

Over 150 lines: CLI/dispatcher refusals and persisted runner/fix-ancestry sequences
have distinct inputs and effects. Git, commit_of and validation execution are fakes;
the real runner cases retain validate_one and its finding/record writes.
"""
import contextlib
import io
import json
import re
import sys
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest


def test_stage7_names_every_unfixed_test_failure_before_git(promotion):
    p = promotion
    p.save_rows([p.row()])
    with patch.object(p.cl, "unfixed_failures", return_value=["feat#1", "other#2"]), patch.object(p.cl, "git") as git:
        with pytest.raises(p.cl.PromotionRefused) as error:
            p.cl.stage7(p.team, p.C)
    assert "feat#1" in str(error.value) and "other#2" in str(error.value)
    git.assert_not_called()


def test_stage7_refuses_without_passing_validation(promotion):
    p = promotion
    p.save_rows([p.row(result="fail")])
    with patch.object(p.cl, "git") as git, contextlib.redirect_stderr(io.StringIO()):
        with pytest.raises(p.cl.PromotionRefused) as error:
            p.cl.stage7(p.team, p.C)
    assert all(token in str(error.value) for token in ("0123456789abcdef", "Stage 6", "no passing"))
    git.assert_not_called()


def test_stage7_refuses_commit_not_on_landing(promotion):
    p = promotion
    p.save_rows([p.row()])
    with patch.object(p.cl, "git", return_value=SimpleNamespace(returncode=1, stdout="", stderr="")) as git, \
            patch.object(p.cl, "out", side_effect=p.out), patch.object(p.cl, "stamp_docs") as stamp, \
            contextlib.redirect_stderr(io.StringIO()) as err:
        with pytest.raises(p.cl.PromotionRefused) as error:
            p.cl.stage7(p.team, p.C)
    assert all(token in str(error.value) for token in ("0123456789", "not on", "landing"))
    assert err.getvalue() == ""
    assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)
    stamp.assert_not_called()
    p.team.notify.assert_not_called()


def test_stage7_refuses_checkout_not_on_base_branch(promotion):
    p = promotion
    p.save_rows([p.row()])
    with patch.object(p.cl, "git", side_effect=p.git) as git, patch.object(p.cl, "out", return_value="other-branch"), \
            patch.object(p.cl, "stamp_docs") as stamp, contextlib.redirect_stderr(io.StringIO()) as err:
        with pytest.raises(p.cl.PromotionRefused) as error:
            p.cl.stage7(p.team, p.C)
    assert all(token in str(error.value) for token in ("not on", "main"))
    assert err.getvalue() == ""
    assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)
    stamp.assert_not_called()
    p.team.notify.assert_not_called()


@pytest.mark.parametrize("stamped,review", [("fedcba9876543210", False), (None, False), (None, True)],
                         ids=["stamped", "plain", "open-review"])
def test_stage7_promotes_validated_commit_and_records_and_notifies(stamped, review, promotion):
    p = promotion
    p.save_rows([p.row()])
    if review:
        p.save_finding("feat", {"id": "feat#1", "state": "open", "severity": 2})
    with p.ready(stamped) as (git, stamp):
        assert p.cl.stage7(p.team, p.C) == p.C
    stamp.assert_called_once_with(p.team, p.C, "base-old")
    merges = [call.args for call in git.call_args_list if call.args[1:2] == ("merge",)]
    assert len(merges) == 1 and merges[0][-1] == p.C and "--ff-only" in merges[0]
    assert p.STAMP not in merges[0]
    rows = [json.loads(line) for line in (p.team.dir / "landed.log").read_text().splitlines()]
    assert len(rows) == 1 and rows[0]["promote"] == "0123456789abcdef" and rows[0]["to"] == "main"
    messages = [call.args for call in p.team.notify.call_args_list if call.args[1] == "PUSHED"]
    notice = next(message for recipient, _, message in messages if recipient == "Skippy")
    assert "main" in notice and "Stage 6" in notice
    assert set(re.findall(r"(?<![0-9a-f])[0-9a-f]{10}(?![0-9a-f])", notice)) == {"0123456789"}
    assert any(args[0] == "Backporter" and "0123456789" in args[2] for args in messages)


@pytest.mark.parametrize("base", ["0123456789abcdef", "base-descendant"], ids=["at", "past"])
def test_stage7_base_already_at_or_past_commit_does_nothing(base, promotion):
    p = promotion
    p.save_rows([p.row()])
    out = lambda repo, *args, **kwargs: "main" if args[:2] == ("rev-parse", "--abbrev-ref") else base
    with patch.object(p.cl, "git", return_value=SimpleNamespace(returncode=0, stdout="", stderr="")) as git, \
            patch.object(p.cl, "out", side_effect=out), patch.object(p.cl, "stamp_docs") as stamp:
        p.cl.stage7(p.team, p.C)
    assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)
    stamp.assert_not_called()
    p.team.notify.assert_not_called()


def test_cmd_promote_default_uses_newest_passing(promotion):
    p = promotion
    p.save_rows([p.row(commit="old"), p.row(), p.row(commit="bad", result="fail")])
    with p.ready(None) as (git, _), contextlib.redirect_stderr(io.StringIO()):
        p.cl.cmd_promote(p.team, SimpleNamespace(hash=None))
    assert any(call.args[1:2] == ("merge",) and call.args[-1] == p.C for call in git.call_args_list)


def test_main_refuses_explicit_hash_without_validation(promotion):
    p = promotion
    (p.team.dir / "green").write_text(p.C + "\n")
    with patch.object(p.cl, "Team", return_value=p.team), p.ready(None) as (git, _), \
            patch("codeteam_commit_of.commit_of", return_value=p.C), \
            contextlib.redirect_stderr(io.StringIO()) as err:
        with pytest.raises(SystemExit) as error:
            p.cl.main([str(p.team.manifest), "promote", p.C])
    assert error.value.code == 5
    assert all(token in err.getvalue() for token in ("0123456789abcdef", "Stage 6", "no passing"))
    assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)


@pytest.mark.parametrize("result,tests,review,promoted", [
    ("pass", None, False, True),
    ("pass", [{"name": "suite", "result": "fail"}], False, False),
    ("fail", None, False, False),
    ("pass", None, True, True),
], ids=["pass", "failing-test-row", "failing-run", "open-review"])
def test_validate_run_hands_eligible_result_to_stage7(result, tests, review, promoted, promotion):
    p = promotion
    if review:
        p.save_finding("feat", {"id": "feat#1", "state": "open", "wos": ["w1"]})
    promote = Mock()
    p.validation(p.row(result=result, tests=tests), promote)
    assert promote.call_args_list == ([call(p.team, p.C)] if promoted else [])


def test_validate_run_logs_stage7_refusal_and_returns(promotion):
    p = promotion
    reason = "promotion refused for test"
    promote = Mock(side_effect=p.cl.PromotionRefused(reason))
    with contextlib.redirect_stderr(io.StringIO()) as err:
        result = p.validation(p.row(), promote)
    promote.assert_called_once_with(p.team, p.C)
    assert result["commit"] == "0123456789abcdef"
    assert len(err.getvalue().splitlines()) == 1 and err.getvalue().count(reason) == 1
    assert "Stage 7" in err.getvalue() and "0123456789" in err.getvalue() and ": 5" not in err.getvalue()


def test_validate_run_logs_real_stage7_refusal_reason_once(promotion):
    p = promotion
    with contextlib.redirect_stderr(io.StringIO()) as err:
        result = p.validation(p.row(), Mock(wraps=p.cl.stage7))
    assert result["commit"] == "0123456789abcdef"
    assert len(err.getvalue().splitlines()) == 1
    assert all(token in err.getvalue() for token in ("Stage 7", "0123456789", "0123456789abcdef", "Stage 6", "no passing"))


def test_cmd_promote_reports_refusal_reason_once_with_exit_five(promotion):
    p = promotion
    with contextlib.redirect_stderr(io.StringIO()) as err, \
            patch("codeteam_commit_of.commit_of", return_value=p.C), \
            patch.object(p.cl, "git", return_value=SimpleNamespace(returncode=0, stdout=p.C + "\n", stderr="")) as git:
        with pytest.raises(SystemExit) as error:
            p.cl.cmd_promote(p.team, SimpleNamespace(hash=p.C))
    assert error.value.code == 5 and len(err.getvalue().splitlines()) == 1
    assert all(token in err.getvalue() for token in ("0123456789abcdef", "Stage 6", "no passing"))
    assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)


def test_runner_validates_and_promotes_with_review_finding_open(promotion):
    p = promotion
    p.save_finding("feat", {"id": "feat#1", "state": "open", "wos": ["w1"]})
    (p.team.dir / "landed.log").write_text(json.dumps({"hash": p.H1, "wos": ["w1"]}) + "\n")
    git = Mock(side_effect=p.tick_git)
    p.tick({"result": "pass", "time": "2026-01-01T00:00:00+00:00", "seconds": 1}, git)
    assert [row["commit"] for row in p.cl.validation_rows(p.team)] == [p.C]
    assert any(call.args[1:2] == ("merge",) for call in git.call_args_list)


def test_runner_closes_validation_finding_and_promotes_same_tick(promotion):
    p = promotion
    p.save_finding("validation", {"id": "validation#1", "by": "validation", "test": "a", "commits": [p.C0], "state": "open"})
    git = Mock(side_effect=p.tick_git)
    p.tick({"result": "pass", "time": "2026-01-01T00:00:00+00:00", "seconds": 1}, git)
    finding = p.cl.find_finding(p.team, "validation#1")
    assert finding["state"] == "closed" and finding.get("closed_at") == p.C
    assert any(call.args[1:2] == ("merge",) and "--ff-only" in call.args and call.args[-1] == p.C
               for call in git.call_args_list)


def test_runner_adds_failed_commit_to_existing_validation_finding(promotion):
    p = promotion
    p.save_finding("validation", {"id": "validation#1", "by": "validation", "test": "a", "commits": [p.C0], "state": "open"})
    git = Mock(side_effect=p.tick_git)
    p.tick({"result": "fail", "tail": "FAILED ZONES: a", "time": "2026-01-01T00:00:00+00:00", "seconds": 1}, git)
    findings = p.cl.load_findings(p.team, "validation")
    assert len(findings) == 1 and findings[0]["commits"] == [p.C0, p.C]
    assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)


def test_r24_hazard_refuses_old_commit_then_promotes_fixed_commit(promotion):
    p = promotion
    p.save_rows([p.row()])
    p.save_finding("feat", {"id": "feat#1", "state": "closed", "test": "a", "Ms": [p.H1], "wos": ["w1"], "fixed_by": "w2"})
    (p.team.dir / "landed.log").write_text(json.dumps({"hash": p.H1, "wos": ["w1"]}) + "\n" +
                                         json.dumps({"hash": p.C2, "wos": ["w2"]}) + "\n")
    with patch.object(p.cl, "git", side_effect=p.tick_git) as git, patch.object(p.cl, "out", side_effect=p.out), \
            patch.object(p.cl, "stamp_docs", return_value=None), contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        with pytest.raises(p.cl.PromotionRefused) as error:
            p.cl.stage7(p.team, p.C)
        assert "feat#1" in str(error.value)
        assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)
        with pytest.raises(SystemExit) as error:
            p.cl.cmd_promote(p.team, SimpleNamespace(hash=None))
        assert error.value.code != 0
        assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)
        p.save_rows([p.row(), p.row(commit=p.C2)])
        p.cl.cmd_promote(p.team, SimpleNamespace(hash=None))
        assert any(call.args[1:2] == ("merge",) and call.args[-1] == p.C2 for call in git.call_args_list)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

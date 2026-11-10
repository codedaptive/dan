#!/opt/homebrew/bin/python3 -u
"""Isolated Stage 7 promotion and validation hand-off contracts."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_promote", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

C = "0123456789abcdef"
STAMP = "fedcba9876543210"


def row(commit=C, result="pass", tests=None):
    return {"time": "now", "commit": commit, "result": result, "seconds": 1,
            "tests": tests if tests is not None else [{"name": "suite", "result": "pass", "seconds": 1}]}


def team_at(root):
    repo = root / "repo"
    repo.mkdir()
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                        '[[assistants]]\nname = "Backporter"\nrole = "backporter"\n'
                        '[land]\norchestrator = "Skippy"\n')
    team = cl.Team(str(manifest))
    team.notify = Mock()
    return team


def save_rows(team, rows):
    (team.dir / "validation-results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def git_before_base(repo, *args, **kwargs):
    if args[:2] == ("merge-base", "--is-ancestor"):
        return SimpleNamespace(returncode=0 if args[-1] == "integration" else 1, stdout="", stderr="")
    return SimpleNamespace(returncode=0, stdout="", stderr="")


def fake_out(repo, *args, **kwargs):
    if args[:2] == ("rev-parse", "--abbrev-ref"):
        return "main"
    return "base-old"


def test_stage6_passed_newest_row_for_commit_decides():
    assert cl.stage6_passed([row(result="fail"), row(commit="other"), row()], C) is True
    assert cl.stage6_passed([row(), row(commit="other"), row(result="fail")], C) is False


def test_stage6_passed_requires_every_test_to_pass():
    for result in ("fail", "hung", "error"):
        tests = [{"name": "one", "result": "pass"}, {"name": "two", "result": result}]
        assert cl.stage6_passed([row(tests=tests)], C) is False, result


def test_stage6_passed_rejects_nonpassing_run_results():
    for result in ("fail", "hung", "error"):
        assert cl.stage6_passed([row(result=result)], C) is False, result


def test_stage6_passed_rejects_missing_commit():
    assert cl.stage6_passed([row(commit="other")], C) is False


def test_latest_passing_uses_newest_valid_commit_row():
    rows = [row(commit="old"), row(commit="bad"), row(commit="bad", result="fail"), row(commit="new")]
    assert cl.latest_passing(rows) == "new"
    assert cl.latest_passing(rows[:-1]) == "old"
    assert cl.latest_passing([row(result="hung")]) is None


def test_stage7_names_every_open_fix_before_git():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        with patch.object(cl, "open_fixes", return_value=["feat#1", "other#2"]), \
                patch.object(cl, "git") as git, contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                cl.stage7(team, C)
            except cl.PromotionRefused as exc:
                assert "feat#1" in str(exc) and "other#2" in str(exc)
            else:
                raise AssertionError("Stage 7 accepted open fixes")
        assert err.getvalue() == ""
        git.assert_not_called()


def test_stage7_refuses_without_passing_validation():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        save_rows(team, [row(result="fail")])
        with patch.object(cl, "git") as git, contextlib.redirect_stderr(io.StringIO()):
            try:
                cl.stage7(team, C)
            except cl.PromotionRefused as exc:
                assert str(exc) == "0123456789abcdef has no passing Stage 6 validation; every test must pass"
            else:
                raise AssertionError("Stage 7 accepted failing validation")
        git.assert_not_called()


def test_stage7_refuses_commit_not_on_integration():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        save_rows(team, [row()])
        with patch.object(cl, "git", return_value=SimpleNamespace(returncode=1, stdout="", stderr="")) as git, \
                patch.object(cl, "out", side_effect=fake_out), patch.object(cl, "stamp_docs") as stamp, \
                contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                cl.stage7(team, C)
            except cl.PromotionRefused as exc:
                assert str(exc) == "0123456789 is not on integration"
            else:
                raise AssertionError("Stage 7 accepted a commit outside integration")
        assert err.getvalue() == ""
        assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)
        stamp.assert_not_called()
        team.notify.assert_not_called()


def test_stage7_refuses_checkout_not_on_base_branch():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        save_rows(team, [row()])
        with patch.object(cl, "git", side_effect=git_before_base) as git, \
                patch.object(cl, "out", return_value="other-branch"), patch.object(cl, "stamp_docs") as stamp, \
                contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                cl.stage7(team, C)
            except cl.PromotionRefused as exc:
                assert "is not on main" in str(exc)
            else:
                raise AssertionError("Stage 7 accepted a checkout outside the base branch")
        assert err.getvalue() == ""
        assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)
        stamp.assert_not_called()
        team.notify.assert_not_called()


def test_stage7_records_promoted_commit_and_base_in_landed_log():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        save_rows(team, [row()])
        with patch.object(cl, "git", side_effect=git_before_base), patch.object(cl, "out", side_effect=fake_out), \
                patch.object(cl, "stamp_docs", return_value=STAMP), contextlib.redirect_stdout(io.StringIO()):
            cl.stage7(team, C)
        rows = [json.loads(line) for line in (team.dir / "landed.log").read_text().splitlines()]
        assert len(rows) == 1
        assert rows[0]["promote"] == "0123456789abcdef"
        assert rows[0]["to"] == "main"


def test_stage7_stamps_but_promotes_validated_commit():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        save_rows(team, [row()])
        with patch.object(cl, "git", side_effect=git_before_base) as git, \
                patch.object(cl, "out", side_effect=fake_out), \
                patch.object(cl, "stamp_docs", return_value=STAMP) as stamp, \
                contextlib.redirect_stdout(io.StringIO()):
            assert cl.stage7(team, C) == C
        stamp.assert_called_once_with(team, C, "main")
        merges = [call.args for call in git.call_args_list if len(call.args) > 1 and call.args[1] == "merge"]
        assert len(merges) == 1 and merges[0][-1] == C and "--ff-only" in merges[0]
        assert STAMP not in merges[0]


def test_stage7_pushed_notice_names_validated_commit_and_stage6():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        save_rows(team, [row()])
        with patch.object(cl, "git", side_effect=git_before_base), patch.object(cl, "out", side_effect=fake_out), \
                patch.object(cl, "stamp_docs", return_value=None), contextlib.redirect_stdout(io.StringIO()):
            cl.stage7(team, C)
        messages = [call.args for call in team.notify.call_args_list if call.args[1] == "PUSHED"]
        assert ("Skippy", "PUSHED", "main promoted to 0123456789 (Stage 6 passed at 0123456789).") in messages
        assert any(args[0] == "Backporter" and "0123456789" in args[2] for args in messages)


def test_stage7_base_already_at_or_past_commit_does_nothing():
    for base in (C, "base-descendant"):
        with tempfile.TemporaryDirectory() as tmp:
            team = team_at(Path(tmp))
            save_rows(team, [row()])
            def out(repo, *args, **kwargs):
                return "main" if args[:2] == ("rev-parse", "--abbrev-ref") else base
            with patch.object(cl, "git", return_value=SimpleNamespace(returncode=0, stdout="", stderr="")) as git, \
                    patch.object(cl, "out", side_effect=out), patch.object(cl, "stamp_docs") as stamp:
                cl.stage7(team, C)
            assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)
            stamp.assert_not_called()
            team.notify.assert_not_called()


def test_cmd_promote_default_uses_latest_passing():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        save_rows(team, [row(commit="old"), row(), row(commit="bad", result="fail")])
        with patch.object(cl, "git", side_effect=git_before_base) as git, patch.object(cl, "out", side_effect=fake_out), \
                patch.object(cl, "stamp_docs", return_value=None), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                cl.cmd_promote(team, SimpleNamespace(hash=None))
            except SystemExit as exc:
                raise AssertionError("latest passing validation was refused") from exc
        assert any(call.args[1:2] == ("merge",) and call.args[-1] == C for call in git.call_args_list)


def test_cmd_promote_refuses_explicit_hash_without_validation():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        (team.dir / "green").write_text(C + "\n")
        with patch.object(cl, "Team", return_value=team), patch.object(cl, "git", side_effect=git_before_base) as git, \
                patch.object(cl, "out", side_effect=fake_out), patch.object(cl, "stamp_docs", return_value=None), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                cl.main([str(team.manifest), "promote", C])
            except SystemExit as exc:
                assert exc.code != 0
            else:
                raise AssertionError("promote accepted an unvalidated hash")
        assert not any(call.args[1:2] == ("merge",) for call in git.call_args_list)


def test_cmd_promote_rejects_override_flag():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        with patch.object(cl, "Team", return_value=team), contextlib.redirect_stderr(io.StringIO()):
            try:
                cl.main([str(team.manifest), "promote", C, "--force"])
            except SystemExit as exc:
                assert exc.code != 0
            else:
                raise AssertionError("promote accepted --force")


def test_greens_api_removed():
    assert not hasattr(cl, "greens"), "obsolete green promotion input remains"


def run_validation(team, result, fixes, stage7):
    with patch.object(cl, "halted", return_value=False), patch.object(cl, "stage6_target", return_value=C), \
            patch.object(cl, "alpha_cfg", return_value={"local": True}), patch.object(cl, "validate_due", return_value=True), \
            patch.object(cl, "validate_one", return_value=result), patch.object(cl, "open_fixes", return_value=fixes), \
            patch.object(cl, "stage7", stage7, create=True):
        return cl.cmd_validate_run(team, SimpleNamespace(once=True))


def test_validate_run_promotes_passing_commit():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        promote = Mock()
        run_validation(team, row(), [], promote)
        promote.assert_called_once_with(team, C)


def test_validate_run_does_not_promote_failing_test_row():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        promote = Mock()
        run_validation(team, row(tests=[{"name": "suite", "result": "fail"}]), [], promote)
        promote.assert_not_called()


def test_validate_run_does_not_promote_failing_run():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        promote = Mock()
        run_validation(team, row(result="fail"), [], promote)
        promote.assert_not_called()


def test_validate_run_does_not_promote_when_fix_open_after_comparison():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        promote = Mock()
        run_validation(team, row(), ["feat#1"], promote)
        promote.assert_not_called()


def test_validate_run_logs_stage7_refusal_and_returns():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        promote = Mock(side_effect=cl.PromotionRefused("promotion refused for test"))
        with contextlib.redirect_stderr(io.StringIO()) as err:
            result = run_validation(team, row(), [], promote)
        promote.assert_called_once_with(team, C)
        assert result["commit"] == "0123456789abcdef"
        assert err.getvalue() == "Stage 7 refused at 0123456789: promotion refused for test\n"
        assert ": 5" not in err.getvalue()


def test_validate_run_logs_real_stage7_refusal_reason_once():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        with contextlib.redirect_stderr(io.StringIO()) as err:
            result = run_validation(team, row(), [], Mock(wraps=cl.stage7))
        assert result["commit"] == "0123456789abcdef"
        assert err.getvalue() == ("Stage 7 refused at 0123456789: "
                                  "0123456789abcdef has no passing Stage 6 validation; every test must pass\n")


def test_cmd_promote_reports_refusal_reason_once_with_exit_five():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        with contextlib.redirect_stderr(io.StringIO()) as err, patch.object(cl, "git") as git:
            try:
                cl.cmd_promote(team, SimpleNamespace(hash=C))
            except SystemExit as exc:
                assert exc.code == 5
            else:
                raise AssertionError("promote accepted an unvalidated commit")
        assert err.getvalue() == "0123456789abcdef has no passing Stage 6 validation; every test must pass\n"
        git.assert_not_called()


def test_r22_stage7_refuses_then_promotes_when_finding_closed():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        save_rows(team, [row()])
        (team.dir / "findings").mkdir()
        finding = team.dir / "findings" / "feat.json"
        finding.write_text(json.dumps([{"id": "feat#1", "state": "open", "severity": 2}]))
        with patch.object(cl, "git", side_effect=git_before_base) as git, patch.object(cl, "out", side_effect=fake_out), \
                patch.object(cl, "stamp_docs", return_value=None), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                cl.stage7(team, C)
            except cl.PromotionRefused as exc:
                assert "feat#1" in str(exc)
            else:
                raise AssertionError("Stage 7 promoted with an open finding")
            git.assert_not_called()
            finding.write_text(json.dumps([{"id": "feat#1", "state": "closed", "severity": 2}]))
            assert cl.stage7(team, C) == C
        assert any(call.args[1:2] == ("merge",) and call.args[-1] == C for call in git.call_args_list)


failed = 0
for test in [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]:
    try:
        test()
        print(f"  PASS {test.__name__}")
    except (Exception, SystemExit) as exc:
        failed += 1
        print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
print(f"{failed} failed" if failed else "all passed")
sys.exit(1 if failed else 0)

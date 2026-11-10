#!/opt/homebrew/bin/python3 -u
"""Isolated contracts for Stage 6 validation."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import subprocess
import tempfile
import traceback
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_validate", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def make_team(root):
    repo = root / "repo"
    repo.mkdir()
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{root / "team"}"\n'
                        '[land]\norchestrator = "Skippy"\n')
    team = cl.Team(str(manifest))
    team.zones = {"a": ["src/a"], "b": ["src/b"]}
    team.notify = Mock()
    return team


def test_validation_commit_selects_newest_reviewed():
    reviewed = Mock(side_effect=lambda c: ["w"] if c == "new" else [])
    assert cl.validation_commit(["new", "middle", "old"], reviewed) == "middle"
    assert [c.args[0] for c in reviewed.call_args_list] == ["new", "middle"]


def test_validation_commit_none_when_all_unreviewed():
    assert cl.validation_commit(["new", "old"], lambda c: ["w"]) is None


def test_stage6_target_refuses_open_fix():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "open_fixes", return_value=[{"id": "f#1"}]), patch.object(cl, "git") as git:
            assert cl.stage6_target(team) is None
            git.assert_not_called()


def test_stage6_target_refuses_pending_recheck():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "open_fixes", return_value=[]), patch.object(cl, "read_recheck", return_value=[{"M": "x"}]), patch.object(cl, "git") as git:
            assert cl.stage6_target(team) is None
            git.assert_not_called()


def test_last_validated_skips_error_and_toolchain():
    rows = [{"commit": "a", "result": "pass"}, {"commit": "b", "result": "hung"},
            {"commit": "c", "result": "error"}, {"commit": "d", "result": "toolchain"}]
    assert cl.last_validated(rows) == "b"
    assert cl.last_validated(rows[2:]) is None


def test_validate_due_skip_last_and_retry_error():
    rows = [{"commit": "a", "result": "pass", "time": "1970-01-01T00:00:00+00:00"},
            {"commit": "b", "result": "error", "time": "1970-01-01T00:01:40+00:00"}]
    assert cl.validate_due(rows, None, 110, 60) is False
    assert cl.validate_due(rows, "a", 110, 60) is False
    assert cl.validate_due(rows, "b", 110, 60) is False
    assert cl.validate_due(rows, "b", 161, 60) is True


def test_default_tier_is_validate_suite_with_step_log():
    with tempfile.TemporaryDirectory() as tmp:
        a = cl.alpha_cfg(make_team(Path(tmp)))
        assert a["suite"].split()[-1] == "validate-suite"
        assert a["steps"] is True


def test_validate_suite_selects_validation_steps_without_compile():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "zone_tests", side_effect=lambda t, tree, z, cls, group: [(z, group)]) as zones, \
             patch.object(cl, "repo_test_steps", return_value=[("repo", "validation")]) as repo, \
             patch.object(cl, "compile_steps") as compile_steps, \
             patch.object(cl, "run_steps", return_value=(True, ["PASS suite (1 s)"])) as run, \
             contextlib.redirect_stdout(io.StringIO()):
            try:
                cl.cmd_validate_suite(team, SimpleNamespace())
            except SystemExit as ex:
                assert ex.code == 0
        assert [c.args[2] for c in zones.call_args_list] == ["a", "b"]
        assert all(c.args[3] == "full" and c.kwargs["group"] == "validation" for c in zones.call_args_list)
        assert repo.call_args.args[2:4] == ("validation", "full")
        assert repo.call_args.args[1] == "tests/validation"
        assert run.call_args.args[1] == [("a", "validation"), ("b", "validation"), ("repo", "validation")]
        assert run.call_args.args[2]["CODETEAM_TEST_GROUP"] == "validation"
        compile_steps.assert_not_called()


def test_remote_group_and_hang_settings_and_hung_result():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        team.cfg.update({"hang_min": 7, "hang_cpu_pct": 3})
        a = {"host": "fake", "path": "/clone", "suite": "suite", "toolchain": ["true"]}
        response = SimpleNamespace(stdout='{"hash":"abc","result":"hung","seconds":12,"tail":""}\n', stderr="", returncode=0)
        with patch.object(cl, "ssh", return_value=response) as ssh, patch.object(cl, "toolchain_fp", return_value="fp"):
            result = cl.run_land_check(team, a, "abc", "validation")
        command = ssh.call_args.args[1]
        assert "CODETEAM_TEST_GROUP=validation" in command
        assert "CODETEAM_HANG_WINDOW=420" in command
        assert "CODETEAM_HANG_CPU_PCT=3" in command
        assert result["result"] == "hung"


def test_remote_script_preserves_ignored_files_and_logs_while_running():
    assert "git clean -q -fd " in cl.REMOTE_CHECK
    assert "git clean -q -fdx" not in cl.REMOTE_CHECK
    assert "hung" in cl.REMOTE_CHECK
    assert "land-check-logs" in cl.REMOTE_CHECK
    assert cl.REMOTE_CHECK.index("land-check-logs") < cl.REMOTE_CHECK.index('sh -c "$suite"')


def test_validation_steps_log_parses_all_outcomes():
    log = "PASS tests a (3 s)\nFAIL tests b (7 s)\nHUNG repo (12 s)\nnoise\n"
    assert cl.validation_tests({"result": "hung", "seconds": 22}, log, []) == [
        {"name": "tests a", "result": "pass", "seconds": 3},
        {"name": "tests b", "result": "fail", "seconds": 7},
        {"name": "repo", "result": "hung", "seconds": 12}]


def test_validation_cut_off_step_adds_suite():
    assert cl.validation_tests({"result": "fail", "seconds": 4}, "PASS tests a (2 s)\n", []) == [
        {"name": "tests a", "result": "pass", "seconds": 2},
        {"name": "suite", "result": "fail", "seconds": 4}]


def test_validation_team_pass_closes_open_names():
    assert cl.validation_tests({"result": "pass", "seconds": 5}, None, ["a", "b"]) == [
        {"name": "suite", "result": "pass", "seconds": 5},
        {"name": "a", "result": "pass", "seconds": None},
        {"name": "b", "result": "pass", "seconds": None}]


def test_validation_failed_zones_uses_last_line():
    rows = cl.validation_tests({"result": "fail", "seconds": 9, "tail": "FAILED ZONES: old|FAILED ZONES: a b"}, None, ["a", "c"])
    assert rows == [{"name": "a", "result": "fail", "seconds": None},
                    {"name": "b", "result": "fail", "seconds": None},
                    {"name": "c", "result": "pass", "seconds": None}]


def test_validation_hung_failed_modules_also_records_suite():
    rows = cl.validation_tests({"result": "hung", "seconds": 20, "tail": "FAILED MODULES: a b"}, None, ["c"])
    assert rows == [{"name": "a", "result": "fail", "seconds": None},
                    {"name": "b", "result": "fail", "seconds": None},
                    {"name": "c", "result": "pass", "seconds": None},
                    {"name": "suite", "result": "hung", "seconds": 20}]


def test_validation_failure_without_names_is_suite():
    assert cl.validation_tests({"result": "fail", "seconds": 4, "tail": "failed"}, None, ["a"]) == [
        {"name": "suite", "result": "fail", "seconds": 4}]


def test_validation_zone_resolves_step_and_path():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        assert cl.validation_zone(team, "tests a (src/a)") == "a"
        assert cl.validation_zone(team, "src/b/test_x.py") == "b"
        assert cl.validation_zone(team, "suite") == "orc"
        assert cl.validation_zone(team, "tests/validation") == "orc"


def test_df_free_gib_uses_available_kib():
    df = "Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/disk 209715200 104857600 78643200 58% /\n"
    assert cl.df_free_gib(df) == 75.0
    assert cl.df_free_gib("not df output") is None


def test_floor_clean_command_only_ignored_and_excludes_keep():
    import shlex
    command = cl.floor_clean_command("/clone", ["keep"])
    assert shlex.split(command) == ["cd", "/clone", "&&", "git", "clean", "-q", "-f", "-d", "-X", "--", ".", ":!.codegraph", ":!keep"]


def test_stage4_does_not_close_validation_findings():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        finding = {"id": "validation#1", "by": "validation", "test": "tests a", "state": "open"}
        with patch.object(cl, "all_findings", return_value=[finding]), patch.object(cl, "update_finding") as update:
            cl.apply_recheck_findings(team, {"M": "abc"}, {}, [{"name": "tests a", "result": "pass"}], "now")
        update.assert_not_called()


def test_landed_notices_does_not_spawn_alpha():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "alpha_cfg", return_value={"host": "fake"}), patch.object(cl.subprocess, "Popen") as spawn:
            cl.landed_notices(team, {"reach": [], "wo": "w"}, "abc")
        assert not (team.dir / "alpha-latest").exists()
        spawn.assert_not_called()


def test_service_jobs_includes_validation_runner():
    with tempfile.TemporaryDirectory() as tmp:
        jobs = cl.service_jobs(make_team(Path(tmp)))
        assert ("com.bob.codeteam-validate.sample", "validate-run") in [(label, cmd) for label, cmd, _, _ in jobs]


def assert_cli_rejects(name):
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "Team", return_value=team), contextlib.redirect_stderr(io.StringIO()):
            try:
                cl.main([str(team.manifest), name, "--help"])
            except SystemExit as ex:
                assert ex.code != 0, f"{name} is still accepted"
            else:
                raise AssertionError(f"{name} is still accepted")


def test_full_suite_cli_removed():
    assert_cli_rejects("full-suite")


def test_alpha_run_cli_removed():
    assert_cli_rejects("alpha-run")


def test_alpha_bisect_cli_removed():
    assert_cli_rejects("alpha-bisect")


def test_stage6_target_nothing_reviewed():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "open_fixes", return_value=[]), patch.object(cl, "read_recheck", return_value=[]), \
             patch.object(cl, "out", return_value="new\nold\n"), \
             patch.object(cl, "unreviewed_up_to", return_value=["w"]) as unreviewed:
            assert cl.stage6_target(team) is None
            assert [c.args[1] for c in unreviewed.call_args_list] == ["new", "old"]


def test_stage6_target_uses_stage5_review_at_each_candidate():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "open_fixes", return_value=[]), patch.object(cl, "read_recheck", return_value=[]), \
             patch.object(cl, "out", return_value="new\nreviewed\nold\n"), \
             patch.object(cl, "unreviewed_up_to", side_effect=lambda t, c: ["w"] if c == "new" else []) as unreviewed:
            assert cl.stage6_target(team) == "reviewed"
            assert [c.args[1] for c in unreviewed.call_args_list] == ["new", "reviewed"]


def test_disk_check_below_floor_cleans_and_reports_after():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        a = {"host": "fake", "path": "/clone", "keep": ["keep"]}
        before = SimpleNamespace(returncode=0, stdout="Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/x 100000000 1 52428800 1% /\n", stderr="")
        after = SimpleNamespace(returncode=0, stdout="Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/x 100000000 1 73400320 1% /\n", stderr="")
        with patch.object(cl, "ssh", side_effect=[before, SimpleNamespace(returncode=0, stdout="", stderr=""), after]) as ssh:
            disk = cl.disk_check(team, a)
        assert disk == {"free_gib": 50.0, "floor_gib": 60, "cleaned": True, "free_after_gib": 70.0}
        assert "-X" in ssh.call_args_list[1].args[1]
        assert ":!.codegraph" in ssh.call_args_list[1].args[1]
        assert ":!keep" in ssh.call_args_list[1].args[1]


def test_disk_check_above_floor_does_not_clean():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        a = {"host": "fake", "path": "/clone"}
        df = SimpleNamespace(returncode=0, stdout="Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/x 100000000 1 73400320 1% /\n", stderr="")
        with patch.object(cl, "ssh", return_value=df) as ssh:
            assert cl.disk_check(team, a) == {"free_gib": 70.0, "floor_gib": 60, "cleaned": False}
        assert ssh.call_count == 1


def test_disk_check_failed_df_does_not_clean():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "ssh", return_value=SimpleNamespace(returncode=1, stdout="", stderr="df failed")) as ssh:
            assert "error" in cl.disk_check(team, {"host": "fake", "path": "/clone"})
        assert ssh.call_count == 1


def test_validation_findings_open_add_close_and_route():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        failed = [{"name": "tests a (src/a)", "result": "fail", "seconds": 2}]
        cl.apply_validation_findings(team, "1234567890aaaa", failed, "t1")
        path = team.dir / "findings" / "validation.json"
        items = json.loads(path.read_text())
        assert len(items) == 1
        assert (items[0]["id"], items[0]["by"], items[0]["zone"], items[0]["commits"], items[0]["state"]) == (
            "validation#1", "validation", "a", ["1234567890aaaa"], "open")
        recipient, kind, text = team.notify.call_args.args
        assert (recipient, kind) == ("Coord-a", "REQUEST")
        assert "FIX-FORWARD validation#1" in text and "--fixes validation#1" in text
        team.notify.reset_mock()
        cl.apply_validation_findings(team, "bbbbbbbbbbcccc", failed, "t2")
        items = json.loads(path.read_text())
        assert items[0]["commits"] == ["1234567890aaaa", "bbbbbbbbbbcccc"]
        team.notify.assert_not_called()
        cl.apply_validation_findings(team, "ccccccccccdddd", [{"name": "tests a (src/a)", "result": "pass", "seconds": 1}], "t3")
        item = json.loads(path.read_text())[0]
        assert item["state"] == "closed"
        assert item["reason"] == "passes in validation at C cccccccccc"


def test_validation_findings_orc_routes_to_orchestrator():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        cl.apply_validation_findings(team, "1234567890abc", [{"name": "suite", "result": "hung", "seconds": 2}], "now")
        assert team.notify.call_args.args[:2] == ("Skippy", "REQUEST")


def test_validate_one_writes_validation_record_not_old_results():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        a = {"host": "fake", "path": "/clone", "suite": "suite"}
        res = {"hash": "abc", "result": "pass", "seconds": 3, "time": "now", "disk": {"free_gib": 70, "floor_gib": 60, "cleaned": False}}
        with patch.object(cl, "check_at", return_value=res, create=True), patch.object(cl, "apply_validation_findings", create=True):
            row = cl.validate_one(team, a, "abc")
        assert row["commit"] == "abc" and row["result"] == "pass" and row["time"] == "now"
        assert row["disk"] == {"free_gib": 70, "floor_gib": 60, "cleaned": False}
        assert row["tests"] == [{"name": "suite", "result": "pass", "seconds": 3}]
        assert json.loads((team.dir / "validation-results.jsonl").read_text()) == row
        assert not (team.dir / "results.jsonl").exists()


def test_migrate_default_tier_runs_validation_and_records_result():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl, "v2_layout", return_value=("exchange", "", {}, [])), \
             patch.object(cl, "out", side_effect=[str(team.repo / ".git"), "abc"]), \
             patch.object(cl, "git", return_value=SimpleNamespace(returncode=0, stderr="")), \
             patch.object(cl, "ensure_land_check", return_value=None), \
             patch.object(cl, "run_land_check", return_value={"hash": "abc", "result": "pass", "seconds": 3}) as run, \
             contextlib.redirect_stdout(io.StringIO()):
            try:
                cl.cmd_migrate(team, SimpleNamespace(step="check"))
            except SystemExit as ex:
                assert ex.code == 0
        assert run.call_args.args[1]["suite"].split()[-1] == "validate-suite"
        assert run.call_args.args[3] == "validation"
        assert json.loads((team.dir / "results.jsonl").read_text())["result"] == "pass"


def test_stage6_target_stops_at_last_validated():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        (team.dir / "validation-results.jsonl").write_text(json.dumps({"commit": "last", "result": "pass"}) + "\n")
        with patch.object(cl, "open_fixes", return_value=[]), patch.object(cl, "read_recheck", return_value=[]), \
             patch.object(cl, "out", return_value="new\nlast\nolder\n"), \
             patch.object(cl, "unreviewed_up_to", return_value=["pending"]) as unreviewed:
            assert cl.stage6_target(team) is None
        assert [c.args[1] for c in unreviewed.call_args_list] == ["new", "last"]


def test_validate_run_lock_refuses_second_runner():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        with patch.object(cl.fcntl, "flock", side_effect=BlockingIOError), \
             patch.object(cl, "halted") as halted, contextlib.redirect_stdout(io.StringIO()) as output:
            cl.cmd_validate_run(team, SimpleNamespace(once=True))
        assert "already running" in output.getvalue()
        halted.assert_not_called()


def test_validate_run_once_runs_one_due_target_without_sleep():
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        a = {"local": True, "host": "local", "path": "/clone", "suite": "suite"}
        row = {"commit": "abc", "result": "fail", "tests": []}
        with patch.object(cl, "halted", return_value=False), \
             patch.object(cl, "stage6_target", return_value="abc", create=True), \
             patch.object(cl, "alpha_cfg", return_value=a), \
             patch.object(cl, "validate_due", return_value=True, create=True), \
             patch.object(cl, "validate_one", return_value=row, create=True) as validate, \
             patch.object(cl.time, "sleep") as sleep:
            assert cl.cmd_validate_run(team, SimpleNamespace(once=True)) == row
        validate.assert_called_once_with(team, a, "abc")
        sleep.assert_not_called()


def check_validation_error_notifies(result):
    with tempfile.TemporaryDirectory() as tmp:
        team = make_team(Path(tmp))
        a = {"local": True, "host": "local", "path": "/clone", "suite": "suite"}
        res = {"hash": "abc", "result": result, "detail": "cannot run", "time": "now"}
        with patch.object(cl, "check_at", return_value=res, create=True), patch.object(cl, "tell_bob") as bob:
            cl.validate_one(team, a, "abc")
        assert list(cl.all_findings(team)) == []
        team.notify.assert_called_once()
        recipient, kind, text = team.notify.call_args.args
        assert (recipient, kind) == ("Skippy", "NOTE")
        assert "cannot run" in text
        bob.assert_called_once()


def test_validation_error_notifies_without_opening_findings():
    check_validation_error_notifies("error")


def test_validation_toolchain_notifies_without_opening_findings():
    check_validation_error_notifies("toolchain")


if __name__ == "__main__":
    failed = []
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
            except Exception:
                failed.append(name)
                print(f"FAIL {name}")
                traceback.print_exc()
    print(f"{len(failed)} failed: {', '.join(failed)}")
    raise SystemExit(bool(failed))

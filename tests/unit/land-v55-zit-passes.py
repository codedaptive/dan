"""Unit contracts for zone test steps and v5.5 zit reporting."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_zit_passes", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def _team(tmp_path, zones, root_files=()):
    repo = tmp_path / "repo"
    repo.mkdir()
    return SimpleNamespace(zones=zones, repo=repo,
                           c=lambda key, default: list(root_files) if key == "root_files" else default)


def _steps(monkeypatch, run):
    steps = [("tests land (crates/land)", "test command")]
    zone_tests = Mock(return_value=steps)
    env = {"GROUP": "integration"}
    team_env = Mock(return_value=env)
    run_steps = Mock(side_effect=run)
    monkeypatch.setattr(cl, "zone_tests", zone_tests)
    monkeypatch.setattr(cl, "team_env", team_env)
    monkeypatch.setattr(cl, "run_steps", run_steps)
    monkeypatch.setattr(cl, "zit_slow_tests", Mock(), raising=False)
    return steps, zone_tests, env, team_env, run_steps


def _record(folder, name, key, log, counts=(), result=None):
    record = folder / f".test-record-{name}.json"
    record.write_text(json.dumps({"key": key, "log": log, "counts": list(counts), "result": result}))
    os.utime(record, (2000000000, 2000000000))
    return record


def test_named_zone_uses_integration_and_prints_steps(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": ["crates/land"]})
    steps, zone_tests, env, team_env, run_steps = _steps(
        monkeypatch, lambda *args, **kwargs: (True, ["first line", "second line"]))
    assert cl.zit_passes(team, tmp_path, "land") is True
    zone_tests.assert_called_once_with(team, tmp_path, "land", "post", group="integration")
    team_env.assert_called_once_with(team, "integration")
    run_steps.assert_called_once_with(tmp_path, steps, env, on_result=ANY)
    assert capsys.readouterr() == ("first line\nsecond line\n", "")


def test_orc_discovers_unowned_roots(monkeypatch, tmp_path, capsys):
    for file in ("crates/land/Cargo.toml", "crates/land/tests/a.rs", "crates/cli/Cargo.toml",
                 "crates/cli/tests/a.rs", "crates/testkit/Cargo.toml", "target/debug/x/Cargo.toml",
                 ".jj/repo/Cargo.toml", "docs/readme.md"):
        path = tmp_path / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    team = _team(tmp_path, {"land": ["crates/land"]})
    # The fake recognizes Cargo packages; the walk itself is the unit under test.
    monkeypatch.setattr(cl, "test_folder", lambda folder, d, path_lane: (folder / d / "Cargo.toml").is_file())
    _, zone_tests, _, _, _ = _steps(monkeypatch, lambda *args, **kwargs: (True, ["PASS orc"]))
    assert cl.zit_passes(team, tmp_path, "orc") is True
    zone_tests.assert_called_once_with(team, tmp_path, "orc", "post", group="integration",
                                       roots=["crates/cli", "crates/testkit"])
    assert capsys.readouterr() == ("PASS orc\n", "")


def test_orc_skips_owned_and_build_outputs_but_finds_deep_roots(monkeypatch, tmp_path, capsys):
    for directory in ("crates/land", "crates/land/sub", "crates/cli", "cargo-target/a", "node_modules/a",
                      ".build/a", "other/deep/too/far", "other/a"):
        (tmp_path / directory).mkdir(parents=True, exist_ok=True)
        (tmp_path / directory / "Cargo.toml").touch()
    team = _team(tmp_path, {"land": ["crates/lan*"]})
    monkeypatch.setattr(cl, "test_folder", lambda folder, d, path_lane: (folder / d / "Cargo.toml").is_file())
    _, zone_tests, _, _, _ = _steps(monkeypatch, lambda *args, **kwargs: (True, ["PASS orc"]))
    assert cl.zit_passes(team, tmp_path, "orc") is True
    zone_tests.assert_called_once_with(team, tmp_path, "orc", "post", group="integration",
                                       roots=["crates/cli", "other/a", "other/deep/too/far"])
    assert capsys.readouterr() == ("PASS orc\n", "")


def test_unlistable_folder_has_no_roots(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": ["crates/land"]})
    glob = Path.glob
    def cannot_list(path, pattern):
        if path == tmp_path and pattern == "*":
            raise OSError("cannot list")
        return glob(path, pattern)
    monkeypatch.setattr(Path, "glob", cannot_list)
    zone_tests = Mock(return_value=[])
    monkeypatch.setattr(cl, "zone_tests", zone_tests)
    assert cl.zit_passes(team, tmp_path, "orc") is True
    zone_tests.assert_called_once_with(team, tmp_path, "orc", "post", group="integration", roots=[])
    assert capsys.readouterr() == ("zit orc: no zone integration tests\n", "")


def test_no_steps_prints_none_and_passes(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": ["crates/land"]})
    monkeypatch.setattr(cl, "zone_tests", Mock(return_value=[]))
    run_steps = Mock()
    monkeypatch.setattr(cl, "run_steps", run_steps)
    assert cl.zit_passes(team, tmp_path, "land") is True
    run_steps.assert_not_called()
    assert capsys.readouterr() == ("zit land: no zone integration tests\n", "")


def test_worked_log_example_prints_only_test_summaries(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": ["crates/land"]})
    def run(*args, **kwargs):
        (tmp_path / "one.log").write_text(
            "   Compiling land v0.1.0 (/x/crates/land)\n"
            "     Running unittests src/lib.rs (target/debug/deps/land-8af524f526d3bccd)\n"
            "running 0 tests\n"
            "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 85 filtered out; finished in 0.00s\n"
            "     Running tests/rereview_zit.rs (target/debug/deps/rereview_zit-413d46febb05723f)\n"
            "test two_different_changes_are_refused ... ok\n"
            "test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.81s\n")
        _record(tmp_path, "one", "one crates/land group=integration test-group=integration", "one.log")
        return True, ["PASS tests land (crates/land) (5 s)"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is True
    assert capsys.readouterr() == (
        "PASS tests land (crates/land) (5 s)\n"
        "  ran one crates/land group=integration test-group=integration:\n"
        "    Running unittests src/lib.rs (target/debug/deps/land-8af524f526d3bccd)\n"
        "    test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 85 filtered out; finished in 0.00s\n"
        "    Running tests/rereview_zit.rs (target/debug/deps/rereview_zit-413d46febb05723f)\n"
        "    test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.81s\n", "")


def test_fresh_no_tests_record_passes_zit_and_hides_log(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    def run(*args, **kwargs):
        (tmp_path / "empty.log").write_text("Running tests/empty.rs\ntest result: ok. 0 passed; 0 failed\n")
        _record(tmp_path, "empty", "empty suite", "empty.log", ["0 passed"], result="NO TESTS")
        return True, ["PASS steps"]
    _steps(monkeypatch, run)
    result = cl.zit_passes(team, tmp_path, "land")
    assert capsys.readouterr() == ("PASS steps\n  ran empty suite:\n    no tests\n"
                                  "zit land: no zone integration tests\n", "")
    assert result is True


def test_missing_log_uses_counts_and_records_sort_by_key(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    def run(*args, **kwargs):
        _record(tmp_path, "a", "zebra", "missing-z.log", ["2 passed", "1 failed"])
        _record(tmp_path, "z", "alpha", "missing-a.log", ["Executed 1 test"])
        return True, ["PASS steps"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n  ran alpha:\n    Executed 1 test\n"
                                  "  ran zebra:\n    2 passed\n    1 failed\n", "")


def test_invalid_json_record_is_skipped(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    def run(*args, **kwargs):
        bad = tmp_path / ".test-record-bad.json"
        bad.write_text("not json")
        os.utime(bad, (2000000000, 2000000000))
        _record(tmp_path, "good", "good", "missing.log", ["1 passed"])
        return True, ["PASS steps"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n  ran good:\n    1 passed\n", "")


def test_old_record_is_not_printed(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    old = _record(tmp_path, "old", "old", "missing.log", ["99 failed"])
    os.utime(old, (1, 1))
    def run(*args, **kwargs):
        _record(tmp_path, "new", "new", "missing.log", ["1 passed"])
        return True, ["PASS steps"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n  ran new:\n    1 passed\n", "")


def test_failed_run_still_prints_record_and_returns_false(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    def run(*args, **kwargs):
        (tmp_path / "failure.log").write_text("  Running tests/check.rs\nnoise\n2 failed\n")
        _record(tmp_path, "failure", "failed suite", "failure.log")
        return False, ["FAIL steps"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is False
    assert capsys.readouterr() == ("FAIL steps\n  ran failed suite:\n"
                                  "    Running tests/check.rs\n    2 failed\n", "")


def test_zone_tests_roots_in_order_without_consulting_test_folders(monkeypatch, tmp_path):
    team = SimpleNamespace(m={"lanes": []}, c=lambda key, default: "run {dir} zone={zone} class={cls}")
    folders = Mock(side_effect=AssertionError("test_folders must not be consulted"))
    monkeypatch.setattr(cl, "test_folders", folders)
    assert cl.zone_tests(team, tmp_path, "orc", "post", group="integration",
                         roots=["crates/z", "crates/a"]) == [
        ("tests orc (crates/z)", "run crates/z zone=orc class=post"),
        ("tests orc (crates/a)", "run crates/a zone=orc class=post"),
    ]
    folders.assert_not_called()


def test_zone_tests_none_roots_retains_test_folders(monkeypatch, tmp_path):
    team = SimpleNamespace(m={"lanes": []}, c=lambda key, default: "run {dir} {zone} {cls}")
    folders = Mock(return_value=["crates/land"])
    monkeypatch.setattr(cl, "test_folders", folders)
    assert cl.zone_tests(team, tmp_path, "land", "post", group="integration", roots=None) == [
        ("tests land (crates/land)", "run crates/land land post")]
    folders.assert_called_once_with(team, tmp_path, "land", "integration", ())


def test_zone_tests_lane_command_wins_over_roots(monkeypatch, tmp_path):
    team = SimpleNamespace(m={"lanes": [{"name": "land", "test": "run own tests"}]})
    monkeypatch.setattr(cl, "HERE", Path("/tools"))
    monkeypatch.setattr(cl, "lane_test_key", Mock(return_value="lane-key"))
    folders = Mock(side_effect=AssertionError("test_folders must not be consulted"))
    monkeypatch.setattr(cl, "test_folders", folders)
    assert cl.zone_tests(team, tmp_path, "land", "post", group="integration", roots=["crates/other"]) == [
        ("tests land (its lane's test)",
         "/tools/zone-tool job submit --class post --wait 0 --key lane-key -- sh -c 'run own tests'")]
    folders.assert_not_called()


def test_mixed_pass_and_no_tests_passes_without_none_line(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    def run(*args, **kwargs):
        _record(tmp_path, "a", "empty suite", "missing.log", result="NO TESTS")
        _record(tmp_path, "b", "passing suite", "missing.log", ["2 passed"], result="PASS")
        return True, ["PASS steps"]
    _steps(monkeypatch, run)
    result = cl.zit_passes(team, tmp_path, "land")
    assert result is True
    assert capsys.readouterr() == ("PASS steps\n  ran empty suite:\n    no tests\n"
                                  "  ran passing suite:\n    2 passed\n", "")


@pytest.mark.parametrize("makefile", ["GNUmakefile", "makefile", "Makefile"])
def test_repo_makefile_missing_from_folder_blocks_run(monkeypatch, tmp_path, capsys, makefile):
    team = _team(tmp_path, {"land": []})
    (team.repo / makefile).touch()
    _, _, _, _, run_steps = _steps(monkeypatch, lambda *args, **kwargs: (True, ["PASS steps"]))
    result = cl.zit_passes(team, tmp_path, "land")
    assert result is False
    assert capsys.readouterr() == (
        f"zit land: could not start: no Makefile in {tmp_path} (the repo has {makefile})\n", "")
    run_steps.assert_not_called()


def test_no_makefile_in_repo_or_folder_runs_steps(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    _, _, _, _, run_steps = _steps(monkeypatch, lambda *args, **kwargs: (True, ["PASS steps"]))
    assert cl.zit_passes(team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n", "")
    run_steps.assert_called_once()


def test_missing_expanded_root_files_blocks_run(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []}, ["Cargo.toml", "Cargo.lock", "scripts", "Makefile",
                                            "crates/*/Cargo.toml"])
    for name in ("Cargo.toml", "scripts/tool", "Makefile", "crates/z/Cargo.toml", "crates/a/Cargo.toml"):
        path = team.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    (tmp_path / "Makefile").touch()
    _, _, _, _, run_steps = _steps(monkeypatch, lambda *args, **kwargs: (True, ["PASS steps"]))
    result = cl.zit_passes(team, tmp_path, "land")
    assert result is False
    assert capsys.readouterr() == (
        f"zit land: could not start: folder too narrow: {tmp_path} lacks Cargo.toml, scripts, "
        "crates/a/Cargo.toml, crates/z/Cargo.toml that the repo has\n", "")
    run_steps.assert_not_called()


def test_both_preflight_diagnostics_print_in_order(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []}, ["Cargo.toml"])
    (team.repo / "Makefile").touch()
    (team.repo / "Cargo.toml").touch()
    _, _, _, _, run_steps = _steps(monkeypatch, lambda *args, **kwargs: (True, ["PASS steps"]))
    result = cl.zit_passes(team, tmp_path, "land")
    assert result is False
    assert capsys.readouterr() == (
        f"zit land: could not start: no Makefile in {tmp_path} (the repo has Makefile)\n"
        f"zit land: could not start: folder too narrow: {tmp_path} lacks Cargo.toml that the repo has\n", "")
    run_steps.assert_not_called()


@pytest.mark.parametrize("error", [
    "make: *** No rule to make target `test-one'.  Stop.",
    "make: *** No rule to make target 'test-one'.  Stop.",
    "make: *** No rule to make target ‘test-one’.  Stop.",
])
def test_no_test_target_in_failed_record_is_reported(monkeypatch, tmp_path, capsys, error):
    team = _team(tmp_path, {"land": []})
    def run(*args, **kwargs):
        (tmp_path / "failure.log").write_text(error + "\n")
        _record(tmp_path, "failure", "land integration", "failure.log", result="FAIL")
        return False, ["FAIL steps"]
    _steps(monkeypatch, run)
    result = cl.zit_passes(team, tmp_path, "land")
    assert result is False
    assert capsys.readouterr() == (
        "FAIL steps\n  ran land integration:\n"
        f"zit land: could not start: no test target: the Makefile in {tmp_path} has no test-one (land integration)\n", "")


def test_no_steps_skips_missing_makefile_check(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    (team.repo / "Makefile").touch()
    monkeypatch.setattr(cl, "zone_tests", Mock(return_value=[]))
    run_steps = Mock()
    monkeypatch.setattr(cl, "run_steps", run_steps)
    assert cl.zit_passes(team, tmp_path, "land") is True
    assert capsys.readouterr() == ("zit land: no zone integration tests\n", "")
    run_steps.assert_not_called()


@pytest.mark.parametrize("ok", [True, False], ids=["pass", "fail"])
def test_step_results_reach_slow_tests_in_order(monkeypatch, capsys, ok):
    team = SimpleNamespace(zones={"cli": ["bin"]})
    folder = Path("/unused")
    results = [{"name": "first", "seconds": 12}, {"name": "second", "seconds": 34}]
    def run(*args, **kwargs):
        assert "on_result" in kwargs
        for result in results:
            kwargs["on_result"](result)
        return ok, ["step output"]
    _steps(monkeypatch, run)
    monkeypatch.setitem(cl.zit_passes.__globals__, "_could_not_start", lambda *args: [])
    monkeypatch.setitem(cl.zit_passes.__globals__, "_print_records", lambda *args: ([], []))
    monkeypatch.setattr(cl, "time", SimpleNamespace(time=lambda: 100))
    def report(*args):
        assert capsys.readouterr().out == "step output\n"
    cl.zit_slow_tests.side_effect = report
    assert cl.zit_passes(team, folder, "cli") is ok
    cl.zit_slow_tests.assert_called_once_with(team, folder, "cli", results)


def test_no_steps_does_not_report_slow_tests(monkeypatch):
    team = SimpleNamespace(zones={"cli": ["bin"]})
    monkeypatch.setattr(cl, "zone_tests", Mock(return_value=[]))
    report = Mock()
    monkeypatch.setattr(cl, "zit_slow_tests", report, raising=False)
    assert cl.zit_passes(team, Path("/unused"), "cli") is True
    report.assert_not_called()


def test_could_not_start_does_not_report_slow_tests(monkeypatch):
    team = SimpleNamespace(zones={"cli": ["bin"]})
    _steps(monkeypatch, lambda *args, **kwargs: (True, []))
    monkeypatch.setitem(cl.zit_passes.__globals__, "_could_not_start", lambda *args: ["missing Makefile"])
    assert cl.zit_passes(team, Path("/unused"), "cli") is False
    cl.zit_slow_tests.assert_not_called()


def _fake_zit_walk(monkeypatch, folder, directories):
    dirs = {folder / name for name in directories}
    real_glob, real_is_dir = Path.glob, Path.is_dir

    def glob(path, pattern):
        if path == folder or path in dirs:
            assert pattern == "*"
            return iter(sorted(entry for entry in dirs if entry.parent == path))
        return real_glob(path, pattern)

    def is_dir(path):
        return path in dirs or real_is_dir(path)

    monkeypatch.setattr(Path, "glob", glob)
    monkeypatch.setattr(Path, "is_dir", is_dir)
    monkeypatch.setattr(cl, "test_folder", lambda root, d, path_lane: (
        d == "other/pkg" or "/tests/" in f"/{d}/"))
    zone_tests = Mock(return_value=[])
    monkeypatch.setattr(cl, "zone_tests", zone_tests)
    return zone_tests


def _walk_team(zones, keys=None):
    return SimpleNamespace(zones=zones, c=lambda key, default: (keys or {}).get(key, default))


def test_orc_excludes_repo_integration_roots(monkeypatch):
    folder = Path("/virtual-zit")
    team = _walk_team({"zone": ["tests/unit/land-*.py"]})
    zone_tests = _fake_zit_walk(monkeypatch, folder, {
        "tests", "tests/unit", "tests/unit/other", "tests/integration", "tests/integration/deep",
        "other", "other/pkg"})
    cl.zit_passes(team, folder, "orc")
    zone_tests.assert_called_once_with(team, folder, "orc", "post", group="integration",
                                       roots=["other/pkg", "tests/unit/other"])


def test_orc_excludes_repo_validation_roots(monkeypatch):
    folder = Path("/virtual-zit")
    team = _walk_team({"zone": ["tests/unit/land-*.py"]})
    zone_tests = _fake_zit_walk(monkeypatch, folder, {
        "tests", "tests/unit", "tests/unit/other", "tests/validation", "tests/validation/deep",
        "other", "other/pkg"})
    cl.zit_passes(team, folder, "orc")
    zone_tests.assert_called_once_with(team, folder, "orc", "post", group="integration",
                                       roots=["other/pkg", "tests/unit/other"])


def test_orc_descends_unowned_tests_with_repo_walls(monkeypatch):
    folder = Path("/virtual-zit")
    team = _walk_team({"zone": ["owned"]})
    zone_tests = _fake_zit_walk(monkeypatch, folder, {
        "tests", "tests/unit", "tests/integration", "tests/validation"})
    cl.zit_passes(team, folder, "orc")
    zone_tests.assert_called_once_with(team, folder, "orc", "post", group="integration",
                                       roots=["tests/unit"])


def test_named_zone_with_integration_paths_uses_no_roots(monkeypatch):
    folder = Path("/virtual-zit")
    team = _walk_team({"zone": ["tests/integration", "tests/validation"]})
    zone_tests = _fake_zit_walk(monkeypatch, folder, {"tests", "tests/integration", "tests/validation"})
    cl.zit_passes(team, folder, "zone")
    zone_tests.assert_called_once_with(team, folder, "zone", "post", group="integration")


def test_orc_excludes_configured_integration_and_validation_folders(monkeypatch):
    folder = Path("/virtual-zit")
    team = _walk_team({"zone": ["owned"]}, {"integration_tests": "checks/rit", "validation_tests": "checks/val"})
    zone_tests = _fake_zit_walk(monkeypatch, folder, {
        "checks", "checks/rit", "checks/val", "checks/unit", "tests", "tests/integration"})
    monkeypatch.setattr(cl, "test_folder", lambda root, d, path_lane: d in (
        "checks/rit", "checks/val", "checks/unit", "tests/integration"))
    cl.zit_passes(team, folder, "orc")
    zone_tests.assert_called_once_with(team, folder, "orc", "post", group="integration",
                                       roots=["checks/unit", "tests/integration"])


def test_vitest_failed_record_prints_plain_summaries_and_failing_file(monkeypatch, tmp_path, capsys):
    team = _team(tmp_path, {"land": []})
    def run(*args, **kwargs):
        (tmp_path / "vitest.log").write_text(
            "\x1b[31m FAIL \x1b[39m src/b.test.ts > math > adds\n"
            "\x1b[2m Test Files \x1b[22m \x1b[31m1 failed\x1b[39m | 1 passed (2)\n"
            "\x1b[2m      Tests \x1b[22m \x1b[31m1 failed\x1b[39m | 4 passed (5)\n")
        _record(tmp_path, "vitest", "vitest suite", "vitest.log", result="FAIL")
        return False, ["FAIL steps"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is False
    assert capsys.readouterr() == (
        "FAIL steps\n  ran vitest suite:\n"
        "    Test Files  1 failed | 1 passed (2)\n"
        "    Tests  1 failed | 4 passed (5)\n"
        "    failing: src/b.test.ts\n", "")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

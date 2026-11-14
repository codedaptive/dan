"""Unit contracts for zone test steps and v5.5 zit reporting."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_zit_passes", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def _steps(monkeypatch, run):
    steps = [("tests land (crates/land)", "test command")]
    zone_tests = Mock(return_value=steps)
    env = {"GROUP": "integration"}
    team_env = Mock(return_value=env)
    run_steps = Mock(side_effect=run)
    monkeypatch.setattr(cl, "zone_tests", zone_tests)
    monkeypatch.setattr(cl, "team_env", team_env)
    monkeypatch.setattr(cl, "run_steps", run_steps)
    return steps, zone_tests, env, team_env, run_steps


def _record(folder, name, key, log, counts=()):
    record = folder / f".test-record-{name}.json"
    record.write_text(json.dumps({"key": key, "log": log, "counts": list(counts)}))
    os.utime(record, (2000000000, 2000000000))
    return record


def test_named_zone_uses_integration_and_prints_steps(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(zones={"land": ["crates/land"]})
    steps, zone_tests, env, team_env, run_steps = _steps(
        monkeypatch, lambda *args: (True, ["first line", "second line"]))
    assert cl.zit_passes(team, tmp_path, "land") is True
    zone_tests.assert_called_once_with(team, tmp_path, "land", "post", group="integration")
    team_env.assert_called_once_with(team, "integration")
    run_steps.assert_called_once_with(tmp_path, steps, env)
    assert capsys.readouterr() == ("first line\nsecond line\n", "")


def test_orc_discovers_unowned_roots(monkeypatch, tmp_path, capsys):
    for file in ("crates/land/Cargo.toml", "crates/land/tests/a.rs", "crates/cli/Cargo.toml",
                 "crates/cli/tests/a.rs", "crates/testkit/Cargo.toml", "target/debug/x/Cargo.toml",
                 ".jj/repo/Cargo.toml", "docs/readme.md"):
        path = tmp_path / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    team = SimpleNamespace(zones={"land": ["crates/land"]})
    # The fake recognizes Cargo packages; the walk itself is the unit under test.
    monkeypatch.setattr(cl, "test_folder", lambda folder, d, path_lane: (folder / d / "Cargo.toml").is_file())
    _, zone_tests, _, _, _ = _steps(monkeypatch, lambda *args: (True, ["PASS orc"]))
    assert cl.zit_passes(team, tmp_path, "orc") is True
    zone_tests.assert_called_once_with(team, tmp_path, "orc", "post", group="integration",
                                       roots=["crates/cli", "crates/testkit"])
    assert capsys.readouterr() == ("PASS orc\n", "")


def test_orc_skips_owned_and_build_outputs_but_finds_deep_roots(monkeypatch, tmp_path, capsys):
    for directory in ("crates/land", "crates/land/sub", "crates/cli", "cargo-target/a", "node_modules/a",
                      ".build/a", "other/deep/too/far", "other/a"):
        (tmp_path / directory).mkdir(parents=True, exist_ok=True)
        (tmp_path / directory / "Cargo.toml").touch()
    team = SimpleNamespace(zones={"land": ["crates/lan*"]})
    monkeypatch.setattr(cl, "test_folder", lambda folder, d, path_lane: (folder / d / "Cargo.toml").is_file())
    _, zone_tests, _, _, _ = _steps(monkeypatch, lambda *args: (True, ["PASS orc"]))
    assert cl.zit_passes(team, tmp_path, "orc") is True
    zone_tests.assert_called_once_with(team, tmp_path, "orc", "post", group="integration",
                                       roots=["crates/cli", "other/a", "other/deep/too/far"])
    assert capsys.readouterr() == ("PASS orc\n", "")


def test_unlistable_folder_has_no_roots(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(zones={"land": ["crates/land"]})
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
    team = SimpleNamespace(zones={"land": ["crates/land"]})
    monkeypatch.setattr(cl, "zone_tests", Mock(return_value=[]))
    run_steps = Mock()
    monkeypatch.setattr(cl, "run_steps", run_steps)
    assert cl.zit_passes(team, tmp_path, "land") is True
    run_steps.assert_not_called()
    assert capsys.readouterr() == ("zit land: no zone integration tests\n", "")


def test_worked_log_example_prints_only_test_summaries(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(zones={"land": ["crates/land"]})
    def run(*args):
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


def test_fresh_no_tests_record_fails_zit_and_hides_log(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(zones={"land": []})
    def run(*args):
        (tmp_path / "empty.log").write_text("Running tests/empty.rs\ntest result: ok. 0 passed; 0 failed\n")
        record = _record(tmp_path, "empty", "empty suite", "empty.log", ["0 passed"])
        data = json.loads(record.read_text())
        data["result"] = "NO TESTS"
        record.write_text(json.dumps(data))
        os.utime(record, (2000000000, 2000000000))
        return True, ["PASS steps"]
    _steps(monkeypatch, run)
    result = cl.zit_passes(team, tmp_path, "land")
    assert capsys.readouterr() == ("PASS steps\n  ran empty suite:\n    no tests\n", "")
    assert result is False


def test_missing_log_uses_counts_and_records_sort_by_key(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(zones={"land": []})
    def run(*args):
        _record(tmp_path, "a", "zebra", "missing-z.log", ["2 passed", "1 failed"])
        _record(tmp_path, "z", "alpha", "missing-a.log", ["Executed 1 test"])
        return True, ["PASS steps"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n  ran alpha:\n    Executed 1 test\n"
                                  "  ran zebra:\n    2 passed\n    1 failed\n", "")


def test_invalid_json_record_is_skipped(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(zones={"land": []})
    def run(*args):
        bad = tmp_path / ".test-record-bad.json"
        bad.write_text("not json")
        os.utime(bad, (2000000000, 2000000000))
        _record(tmp_path, "good", "good", "missing.log", ["1 passed"])
        return True, ["PASS steps"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n  ran good:\n    1 passed\n", "")


def test_old_record_is_not_printed(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(zones={"land": []})
    old = _record(tmp_path, "old", "old", "missing.log", ["99 failed"])
    os.utime(old, (1, 1))
    def run(*args):
        _record(tmp_path, "new", "new", "missing.log", ["1 passed"])
        return True, ["PASS steps"]
    _steps(monkeypatch, run)
    assert cl.zit_passes(team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n  ran new:\n    1 passed\n", "")


def test_failed_run_still_prints_record_and_returns_false(monkeypatch, tmp_path, capsys):
    team = SimpleNamespace(zones={"land": []})
    def run(*args):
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


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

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


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

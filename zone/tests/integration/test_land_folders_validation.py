# codechi:test zit
"""Zone integration selection and v5.5 reporting."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.folders import validation
from dan.landing.landing import zone_integration_steps
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.fixture
def ports():
    ports = folder_case(no_check_judge=lambda team, zone, files, then: then)
    ports.git_index = ports.git_history
    return ports


def _team(ports, tmp_path, zones, root_files=()):
    repo = tmp_path / "repo"
    ports.files.ensure_folder(repo)
    return SimpleNamespace(m={}, zones=zones, repo=repo,
                           c=lambda key, default: list(root_files) if key == "root_files" else default)


def _steps(ports, monkeypatch, run):
    steps = [("tests land (crates/land)", "test command")]
    zone_tests = Mock(return_value=steps)
    env = {"GROUP": "integration"}
    team_env = Mock(return_value=env)
    run_steps = Mock(side_effect=run)
    ports.zone_tests = zone_tests
    ports.team_env = team_env
    ports.run_steps = run_steps
    monkeypatch.setattr(validation, "zit_slow_tests", Mock(), raising=False)
    return steps, zone_tests, env, team_env, run_steps


def _no_test_files(ports, monkeypatch):
    ports.tree_files = Mock(return_value=[])


def _record(ports, folder, name, key, log, counts=(), result=None):
    record = folder / f".test-record-{name}.json"
    ports.files.write(record, json.dumps({"key": key, "log": log, "counts": list(counts), "result": result}))
    ports.files.set_times(record, (2000000000, 2000000000))
    return record


@pytest.mark.parametrize("files, owned, roots, tracked", [
    pytest.param(("crates/land/Cargo.toml", "crates/land/tests/a.rs", "crates/cli/Cargo.toml", "crates/cli/tests/a.rs",
                  "crates/testkit/Cargo.toml", "target/debug/x/Cargo.toml", ".jj/repo/Cargo.toml", "docs/readme.md"),
                 ["crates/land"], ["crates/cli", "crates/testkit"], (), id="unowned-roots"),
    pytest.param(tuple(f"{d}/Cargo.toml" for d in ("crates/land", "crates/land/sub", "crates/cli", "cargo-target/a",
                                                   "node_modules/a", ".build/a", "other/deep/too/far", "other/a")),
                 ["crates/lan*"], ["crates/cli", "other/a", "other/deep/too/far"], (), id="owned-and-build-outputs-skipped"),
    pytest.param(("crates/land/Cargo.toml", "crates/cli/Cargo.toml", "validation/rit/Cargo.toml",
                  "checks/validation/Cargo.toml"), ["crates/land"], ["crates/cli"], (),
                 id="validation-kind-roots-left-out"),
    pytest.param(("__pycache__/a/Cargo.toml",), [], [], (), id="pycache-skipped"),
    pytest.param(("target/a/Cargo.toml",), [], ["target/a"], ("target/a/Cargo.toml",),
                 id="tracked-build-name-walked"),
])
def test_orc_discovers_unowned_roots(ports, monkeypatch, tmp_path, capsys, files, owned, roots, tracked):
    for file in files:
        path = tmp_path / file
        ports.files.ensure_folder(path.parent)
        ports.files.write(path, b"")
    ports.git_index.init(str(tmp_path))
    ports.git_index.working(str(tmp_path)).files.update({path: b"" for path in tracked})
    if tracked:
        ports.git_index.stage(str(tmp_path), tracked)
    team = _team(ports, tmp_path, {"land": owned})
    ports.test_folder = lambda folder, d, path_lane: ports.files.exists(folder / d / "Cargo.toml")
    _, zone_tests, _, _, _ = _steps(ports, monkeypatch, lambda *args, **kwargs: (True, ["PASS orc"]))
    assert validation.zit_passes(ports, team, tmp_path, "orc") is True
    zone_tests.assert_called_once_with(team, tmp_path, "orc", "post", group="integration", roots=roots)
    assert capsys.readouterr() == ("PASS orc\n", "")


def test_unlistable_folder_has_no_roots(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": ["crates/land"]})
    glob = ports.files.glob
    def cannot_list(path, pattern):
        if path == tmp_path and pattern == "*":
            raise OSError("cannot list")
        return glob(path, pattern)
    monkeypatch.setattr(ports.files, "glob", cannot_list)
    zone_tests = Mock(return_value=[])
    ports.zone_tests = zone_tests
    _no_test_files(ports, monkeypatch)
    assert validation.zit_passes(ports, team, tmp_path, "orc") is True
    zone_tests.assert_called_once_with(team, tmp_path, "orc", "post", group="integration", roots=[])
    assert capsys.readouterr() == ("zit orc: no zone integration tests\n", "")


def test_worked_log_example_prints_only_test_summaries(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": ["crates/land"]})
    def run(*args, **kwargs):
        ports.files.write(tmp_path / "one.log",
            "   Compiling land v0.1.0 (/x/crates/land)\n"
            "     Running unittests src/lib.rs (target/debug/deps/land-8af524f526d3bccd)\n"
            "running 0 tests\n"
            "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 85 filtered out; finished in 0.00s\n"
            "     Running tests/rereview_zit.rs (target/debug/deps/rereview_zit-413d46febb05723f)\n"
            "test two_different_changes_are_refused ... ok\n"
            "test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.81s\n")
        _record(ports, tmp_path, "one", "one crates/land group=integration test-group=integration", "one.log")
        return True, ["PASS tests land (crates/land) (5 s)"]
    _steps(ports, monkeypatch, run)
    assert validation.zit_passes(ports, team, tmp_path, "land") is True
    assert capsys.readouterr() == (
        "PASS tests land (crates/land) (5 s)\n"
        "  ran one crates/land group=integration test-group=integration:\n"
        "    Running unittests src/lib.rs (target/debug/deps/land-8af524f526d3bccd)\n"
        "    test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 85 filtered out; finished in 0.00s\n"
        "    Running tests/rereview_zit.rs (target/debug/deps/rereview_zit-413d46febb05723f)\n"
        "    test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.81s\n", "")


def test_fresh_no_tests_record_passes_zit_and_hides_log(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []})
    def run(*args, **kwargs):
        ports.files.write(tmp_path / "empty.log", "Running tests/empty.rs\ntest result: ok. 0 passed; 0 failed\n")
        _record(ports, tmp_path, "empty", "empty suite", "empty.log", ["0 passed"], result="NO TESTS")
        return True, ["PASS steps"]
    _steps(ports, monkeypatch, run)
    _no_test_files(ports, monkeypatch)
    result = validation.zit_passes(ports, team, tmp_path, "land")
    assert capsys.readouterr() == ("PASS steps\n  ran empty suite:\n    no tests\n"
                                  "zit land: no zone integration tests\n", "")
    assert result is True


def test_missing_log_uses_counts_and_records_sort_by_key(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []})
    def run(*args, **kwargs):
        _record(ports, tmp_path, "a", "zebra", "missing-z.log", ["2 passed", "1 failed"])
        _record(ports, tmp_path, "z", "alpha", "missing-a.log", ["Executed 1 test"])
        return True, ["PASS steps"]
    _steps(ports, monkeypatch, run)
    assert validation.zit_passes(ports, team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n  ran alpha:\n    Executed 1 test\n"
                                  "  ran zebra:\n    2 passed\n    1 failed\n", "")


def test_invalid_json_record_is_skipped(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []})
    def run(*args, **kwargs):
        bad = tmp_path / ".test-record-bad.json"
        ports.files.write(bad, "not json")
        ports.files.set_times(bad, (2000000000, 2000000000))
        _record(ports, tmp_path, "good", "good", "missing.log", ["1 passed"])
        return True, ["PASS steps"]
    _steps(ports, monkeypatch, run)
    assert validation.zit_passes(ports, team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n  ran good:\n    1 passed\n", "")


def test_old_record_is_not_printed(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []})
    old = _record(ports, tmp_path, "old", "old", "missing.log", ["99 failed"])
    ports.files.set_times(old, (1, 1))
    def run(*args, **kwargs):
        _record(ports, tmp_path, "new", "new", "missing.log", ["1 passed"])
        return True, ["PASS steps"]
    _steps(ports, monkeypatch, run)
    assert validation.zit_passes(ports, team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n  ran new:\n    1 passed\n", "")


def test_failed_run_still_prints_record_and_returns_false(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []})
    def run(*args, **kwargs):
        ports.files.write(tmp_path / "failure.log", "  Running tests/check.rs\nnoise\n2 failed\n")
        _record(ports, tmp_path, "failure", "failed suite", "failure.log")
        return False, ["FAIL steps"]
    _steps(ports, monkeypatch, run)
    assert validation.zit_passes(ports, team, tmp_path, "land") is False
    assert capsys.readouterr() == ("FAIL steps\n  ran failed suite:\n"
                                  "    Running tests/check.rs\n    2 failed\n", "")


def test_mixed_pass_and_no_tests_passes_without_none_line(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []})
    def run(*args, **kwargs):
        _record(ports, tmp_path, "a", "empty suite", "missing.log", result="NO TESTS")
        _record(ports, tmp_path, "b", "passing suite", "missing.log", ["2 passed"], result="PASS")
        return True, ["PASS steps"]
    _steps(ports, monkeypatch, run)
    result = validation.zit_passes(ports, team, tmp_path, "land")
    assert result is True
    assert capsys.readouterr() == ("PASS steps\n  ran empty suite:\n    no tests\n"
                                  "  ran passing suite:\n    2 passed\n", "")


@pytest.mark.parametrize("makefile,files,leg", [
    pytest.param("GNUmakefile", None, "", id="GNUmakefile"),
    pytest.param("makefile", None, "", id="makefile"),
    pytest.param("Makefile", None, "", id="Makefile"),
    pytest.param("Makefile", ["tests/x.py"], "base leg ", id="base-leg"),
])
def test_repo_makefile_missing_from_folder_blocks_run(ports, monkeypatch, tmp_path, capsys, makefile, files, leg):
    team = _team(ports, tmp_path, {"land": []})
    ports.files.write(team.repo / makefile, b"")
    _, _, _, _, run_steps = _steps(ports, monkeypatch, lambda *args, **kwargs: (True, ["PASS steps"]))
    result = validation.zit_passes(ports, team, tmp_path, "land", files=files)
    assert result is False
    assert capsys.readouterr() == (
        f"zit land: {leg}could not start: no Makefile in {tmp_path} (the repo has {makefile})\n", "")
    run_steps.assert_not_called()


def test_no_makefile_in_repo_or_folder_runs_steps(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []})
    team.root, team.manifest = tmp_path, tmp_path / "team.toml"
    team.m["env"] = {"TMPDIR": "/tmp", "TIER": "rit"}
    ports.here = Path("/repo/bin")
    _, _, _, _, run_steps = _steps(ports, monkeypatch, lambda *args, **kwargs: (True, ["PASS steps"]))
    del ports.team_env
    assert validation.zit_passes(ports, team, tmp_path, "land") is True
    assert capsys.readouterr() == ("PASS steps\n", "")
    run_steps.assert_called_once()
    assert run_steps.call_args.args[2]["TIER"] == "zit"


@pytest.mark.parametrize("files,leg", [
    pytest.param(None, "", id="zone"),
    pytest.param(["tests/x.py"], "base leg ", id="base-leg"),
])
def test_missing_expanded_root_files_blocks_run(ports, monkeypatch, tmp_path, capsys, files, leg):
    team = _team(ports, tmp_path, {"land": []}, ["Cargo.toml", "Cargo.lock", "scripts", "Makefile",
                                            "crates/*/Cargo.toml"])
    for name in ("Cargo.toml", "scripts/tool", "Makefile", "crates/z/Cargo.toml", "crates/a/Cargo.toml"):
        path = team.repo / name
        ports.files.ensure_folder(path.parent)
        ports.files.write(path, b"")
    ports.files.write(tmp_path / "Makefile", b"")
    _, _, _, _, run_steps = _steps(ports, monkeypatch, lambda *args, **kwargs: (True, ["PASS steps"]))
    result = validation.zit_passes(ports, team, tmp_path, "land", files=files)
    assert result is False
    assert capsys.readouterr() == (
        f"zit land: {leg}could not start: folder too narrow: {tmp_path} lacks Cargo.toml, scripts, "
        "crates/a/Cargo.toml, crates/z/Cargo.toml that the repo has\n", "")
    run_steps.assert_not_called()


def test_both_preflight_diagnostics_print_in_order(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []}, ["Cargo.toml"])
    ports.files.write(team.repo / "Makefile", b"")
    ports.files.write(team.repo / "Cargo.toml", b"")
    _, _, _, _, run_steps = _steps(ports, monkeypatch, lambda *args, **kwargs: (True, ["PASS steps"]))
    result = validation.zit_passes(ports, team, tmp_path, "land")
    assert result is False
    assert capsys.readouterr() == (
        f"zit land: could not start: no Makefile in {tmp_path} (the repo has Makefile)\n"
        f"zit land: could not start: folder too narrow: {tmp_path} lacks Cargo.toml that the repo has\n", "")
    run_steps.assert_not_called()


@pytest.mark.parametrize("error,files,leg", [
    pytest.param("make: *** No rule to make target `test-one'.  Stop.", None, "", id="backtick"),
    pytest.param("make: *** No rule to make target 'test-one'.  Stop.", None, "", id="straight"),
    pytest.param("make: *** No rule to make target ‘test-one’.  Stop.", None, "", id="curly"),
    pytest.param("make: *** No rule to make target 'test-one'.  Stop.", ["tests/x.py"], "base leg ", id="base-leg"),
])
def test_no_test_target_in_failed_record_is_reported(ports, monkeypatch, tmp_path, capsys, error, files, leg):
    team = _team(ports, tmp_path, {"land": []})
    def run(*args, **kwargs):
        ports.files.write(tmp_path / "failure.log", error + "\n")
        _record(ports, tmp_path, "failure", "land integration", "failure.log", result="FAIL")
        return False, ["FAIL steps"]
    _steps(ports, monkeypatch, run)
    result = validation.zit_passes(ports, team, tmp_path, "land", files=files)
    assert result is False
    assert capsys.readouterr() == (
        "FAIL steps\n  ran land integration:\n"
        f"zit land: {leg}could not start: no test target: the Makefile in {tmp_path} has no test-one (land integration)\n", "")


def test_no_steps_skips_missing_makefile_check_and_slow_tests(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []})
    ports.files.write(team.repo / "Makefile", b"")
    ports.zone_tests = Mock(return_value=[])
    _no_test_files(ports, monkeypatch)
    run_steps, report = Mock(), Mock()
    ports.run_steps = run_steps
    monkeypatch.setattr(validation, "zit_slow_tests", report, raising=False)
    assert validation.zit_passes(ports, team, tmp_path, "land") is True
    assert capsys.readouterr() == ("zit land: no zone integration tests\n", "")
    run_steps.assert_not_called()
    report.assert_not_called()


@pytest.mark.parametrize("owns,files,expected,output", [
    pytest.param([], ["tests/integration/test_x.py"], False,
                 "zit land: FAIL: holds integration test file tests/integration/test_x.py and selects no zone check; "
                 "the zone needs a zone check for its tests\n", id="integration"),
    pytest.param([], ["tests/test_x.py"], True, "zit land: no zone integration tests\n", id="unit-only"),
    pytest.param([], ["validation/test_v.py"], True, "zit land: no zone integration tests\n", id="validation-only"),
    pytest.param([], ["lib/x.py"], True, "zit land: no zone integration tests\n", id="no-test-file"),
    pytest.param(["integration/land"], ["integration/land/tests/test_x.py"], True,
                 "zit land: no zone integration tests\n", id="unit-only-in-integration-zone"),
    pytest.param(["integration/land"], ["integration/land/tests/integration/test_x.py"], False,
                 "zit land: FAIL: holds integration test file integration/land/tests/integration/test_x.py and selects "
                 "no zone check; the zone needs a zone check for its tests\n", id="integration-in-integration-zone"),
])
def test_zit_no_steps_checks_zone_integration_tests(ports, tmp_path, capsys, owns, files, expected, output):
    team = _team(ports, tmp_path, {"land": owns})
    ports.zone_tests = Mock(return_value=[])
    ports.tree_files = Mock(return_value=files)
    result = validation.zit_passes(ports, team, tmp_path, "land")
    assert result is expected
    assert capsys.readouterr() == (output, "")


@pytest.mark.parametrize("ok", [True, False], ids=["pass", "fail"])
def test_step_results_reach_slow_tests_in_order(ports, monkeypatch, capsys, ok):
    team = SimpleNamespace(m={}, zones={"cli": ["bin"]}, c=lambda key, default=None: default)
    folder = Path("/unused")
    results = [{"name": "first", "outcome": "PASS", "seconds": 12},
               {"name": "second", "outcome": "PASS", "seconds": 34}]
    def run(*args, **kwargs):
        assert "on_result" in kwargs
        for result in results:
            kwargs["on_result"](result)
        return ok, ["step output"]
    _steps(ports, monkeypatch, run)
    monkeypatch.setattr(validation, "_could_not_start", lambda *args: [])
    monkeypatch.setattr(validation, "_print_records", lambda *args: ([], []))
    def report(*args):
        assert capsys.readouterr().out == "step output\n"
    validation.zit_slow_tests.side_effect = report
    assert validation.zit_passes(ports, team, folder, "cli") is ok
    validation.zit_slow_tests.assert_called_once_with(ports, team, folder, "cli", results)


def test_could_not_start_does_not_report_slow_tests(ports, monkeypatch):
    team = SimpleNamespace(m={}, zones={"cli": ["bin"]}, c=lambda key, default=None: default)
    _steps(ports, monkeypatch, lambda *args, **kwargs: (True, []))
    monkeypatch.setattr(validation, "_could_not_start", lambda *args: ["missing Makefile"])
    assert validation.zit_passes(ports, team, Path("/unused"), "cli") is False
    validation.zit_slow_tests.assert_not_called()


def _fake_zit_walk(ports, monkeypatch, folder, directories):
    for name in directories:
        ports.files.ensure_folder(folder / name)
    ports.test_folder = lambda root, d, path_lane: (
        d == "other/pkg" or "/tests/" in f"/{d}/")
    zone_tests = Mock(return_value=[])
    ports.zone_tests = zone_tests
    _no_test_files(ports, monkeypatch)
    return zone_tests


def _walk_team(zones, keys=None):
    return SimpleNamespace(m={}, zones=zones, c=lambda key, default: (keys or {}).get(key, default))


@pytest.mark.parametrize("excluded", ["integration", "validation"], ids=["integration", "validation"])
def test_orc_excludes_repo_test_roots(ports, monkeypatch, excluded):
    folder = Path("/virtual-zit")
    team = _walk_team({"zone": ["tests/unit/land-*.py"]})
    zone_tests = _fake_zit_walk(ports, monkeypatch, folder, {
        "tests", "tests/unit", "tests/unit/other", f"tests/{excluded}", f"tests/{excluded}/deep",
        "other", "other/pkg"})
    validation.zit_passes(ports, team, folder, "orc")
    zone_tests.assert_called_once_with(team, folder, "orc", "post", group="integration",
                                       roots=["other/pkg", "tests/unit/other"])


def test_orc_descends_unowned_tests_with_repo_walls(ports, monkeypatch):
    folder = Path("/virtual-zit")
    team = _walk_team({"zone": ["owned"]})
    zone_tests = _fake_zit_walk(ports, monkeypatch, folder, {
        "tests", "tests/unit", "tests/integration", "tests/validation"})
    validation.zit_passes(ports, team, folder, "orc")
    zone_tests.assert_called_once_with(team, folder, "orc", "post", group="integration",
                                       roots=["tests/unit"])


def test_named_zone_with_integration_paths_uses_no_roots(ports, monkeypatch):
    folder = Path("/virtual-zit")
    team = _walk_team({"zone": ["tests/integration", "tests/validation"]})
    zone_tests = _fake_zit_walk(ports, monkeypatch, folder, {"tests", "tests/integration", "tests/validation"})
    validation.zit_passes(ports, team, folder, "zone")
    zone_tests.assert_called_once_with(team, folder, "zone", "post", group="integration", files=(), base=None)


def test_orc_excludes_configured_integration_and_validation_folders(ports, monkeypatch):
    folder = Path("/virtual-zit")
    team = _walk_team({"zone": ["owned"]}, {"integration_tests": "checks/rit", "validation_tests": "checks/val"})
    zone_tests = _fake_zit_walk(ports, monkeypatch, folder, {
        "checks", "checks/rit", "checks/val", "checks/unit", "tests", "tests/integration"})
    ports.test_folder = lambda root, d, path_lane: d in (
        "checks/rit", "checks/val", "checks/unit", "tests/integration")
    validation.zit_passes(ports, team, folder, "orc")
    zone_tests.assert_called_once_with(team, folder, "orc", "post", group="integration",
                                       roots=["checks/unit", "tests/integration"])


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation, 'no_check_judge', 'run_steps', 'team_env', 'test_folder', 'zone_tests')
    isolate(monkeypatch, zone_integration_steps, 'zone_tests')


def test_vitest_failed_record_prints_plain_summaries_and_failing_file(ports, monkeypatch, tmp_path, capsys):
    team = _team(ports, tmp_path, {"land": []})
    def run(*args, **kwargs):
        ports.files.write_text(tmp_path / "vitest.log",
            "\x1b[31m FAIL \x1b[39m src/b.test.ts > math > adds\n"
            "\x1b[2m Test Files \x1b[22m \x1b[31m1 failed\x1b[39m | 1 passed (2)\n"
            "\x1b[2m      Tests \x1b[22m \x1b[31m1 failed\x1b[39m | 4 passed (5)\n")
        _record(ports, tmp_path, "vitest", "vitest suite", "vitest.log", result="FAIL")
        return False, ["FAIL steps"]
    _steps(ports, monkeypatch, run)
    assert validation.zit_passes(ports, team, tmp_path, "land") is False
    assert capsys.readouterr() == (
        "FAIL steps\n  ran vitest suite:\n"
        "    Test Files  1 failed | 1 passed (2)\n"
        "    Tests  1 failed | 4 passed (5)\n"
        "    failing: src/b.test.ts\n", "")


@pytest.mark.parametrize("extra", [[], ["app"]])
def test_orc_skips_only_configured_vendor_roots(ports, tmp_path, extra):
    team = SimpleNamespace(m={}, zones={}, c={"zit_skip": ["kernel", "kernel-*"]}.get)
    for root in ["kernel", "kernel-grammars", *extra]:
        ports.files.ensure_folder(tmp_path / root / "tests")
    ports.test_folder = lambda folder, d, path_lane: ports.files.is_dir(folder / d / "tests")
    assert validation._unowned_roots(ports, team, tmp_path) == extra

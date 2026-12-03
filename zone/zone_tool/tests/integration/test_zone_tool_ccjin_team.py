import json
import os
from pathlib import Path
import re
import shutil

import pytest


@pytest.mark.parametrize("variables,selected,via_path", [
    pytest.param({"CODETEAM_TEST_GROUP": "unit"}, "pkg-test", False, id="unit"),
    pytest.param({"CODETEAM_TEST_GROUP": "integration"}, "pkg-zone", False, id="integration"),
    pytest.param({"CODETEAM_TEST_GROUP": "validation"}, "pkg-validation", False, id="validation"),
    pytest.param({"GROUP": "integration"}, "pkg-zone", False, id="group-fallback"),
    pytest.param({}, "pkg-test", False, id="default-unit"),
    pytest.param({"CODETEAM_TEST_GROUP": "validation", "GROUP": "integration"}, "pkg-validation", False, id="group-precedence"),
    pytest.param({}, "pkg-test", True, id="ccjin-on-path"),
])
def test_ccjin_team_test(jin_team, variables, selected, via_path):
    repo, env, tool, _, _ = jin_team
    if selected != "pkg-test":      # a request folder runs a folder outside the unit group only as a landing's run
        env["CODETEAM_LANDING"] = "1"
    env.pop("CODETEAM_TEST_GROUP")
    env.update(variables)
    if via_path:
        env["PATH"] = str(Path(env.pop("ZONE_CCJIN")).parent) + os.pathsep + env["PATH"]
    result = tool("test", "--key", "one pkg", "--scope", "pkg", "--", "sh", "-c", "touch ran; exit 7")
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert any(line.startswith("ccjin run ") and selected in line.split() and "--json" not in line for line in lines)
    assert f"{selected}  test  proven  ran " in result.stdout
    assert not (repo / "ran").exists()
    assert not list(repo.rglob(".test-record*"))
    assert not (repo / ".git/zone-test-commits.jsonl").exists()


@pytest.mark.parametrize("key", [
    pytest.param("one pkg", id="bare"),
    pytest.param("one pkg pytest=-q", id="filter-words"),
])
def test_ccjin_team_budget(jin_team, key):
    repo, env, tool, _, _ = jin_team
    args = ("test", "--key", key, "--scope", "pkg", "--", "false")
    first = tool(*args)
    assert first.returncode == 0, first.stdout + first.stderr
    guard = repo / ".git/codeteam-test-guards.json"
    assert json.loads(guard.read_text())["whole"].get(key, 0) == 1
    second = tool(*args)
    assert second.returncode == 0, second.stdout + second.stderr
    assert json.loads(guard.read_text())["whole"].get(key, 0) == 1
    assert "answered" in second.stdout
    env["ZONE_WHOLE_BUDGET"] = "1"
    env.pop("CODETEAM_BUILDQ_TICKET", None)
    (repo / "pkg/mod.py").write_text("value = 1\n# edited\n")
    third = tool("job", "submit", "--class", "dev", "--key", key, "--scope", "pkg", "--", "true")
    assert third.returncode == 5, third.stdout + third.stderr
    assert "zone-test: REFUSED: this request worktree has used its 1 whole runs of pkg" in third.stdout


@pytest.mark.parametrize("fixed", [pytest.param(False, id="still-failing"), pytest.param(True, id="fixed")])
def test_ccjin_team_failed_pytest_first(jin_team, fixed):
    repo, _, tool, _, _ = jin_team
    (repo / "pkg/mod.py").write_text("value = 0\n")
    args = ("test", "--key", "one pkg", "--scope", "pkg", "--", "true")
    first = tool(*args)
    assert first.returncode == 1, first.stdout + first.stderr
    if fixed:
        (repo / "pkg/mod.py").write_text("value = 1\n")
    second = tool(*args)
    assert second.returncode == (0 if fixed else 1), second.stdout + second.stderr
    lines = [line for line in second.stdout.splitlines() if line.startswith("ccjin run ")]
    assert "ccjin run pkg-test --failed" in lines
    if fixed:
        assert "ccjin run pkg-test" in lines
        assert lines.index("ccjin run pkg-test --failed") < lines.index("ccjin run pkg-test")
    else:
        assert "ccjin run pkg-test" not in lines


@pytest.mark.parametrize("verb,state,expected", [
    pytest.param("test-status", "proven", 0, id="status-proven"),
    pytest.param("test-status", "failed", 1, id="status-failed"),
    pytest.param("covered", "proven", 0, id="covered-proven"),
    pytest.param("covered", "failed", 1, id="covered-failed"),
    pytest.param("covered", "empty", 1, id="covered-none"),
    pytest.param("commit-record", "proven", 0, id="commit-proven"),
    pytest.param("commit-record", "failed", 1, id="commit-failed"),
    pytest.param("commit-record", "empty", 2, id="commit-none"),
])
def test_ccjin_team_gates(jin_team, verb, state, expected):
    repo, _, tool, git, jin = jin_team
    if state == "failed":
        (repo / "pkg/mod.py").write_text("value = 0\n")
    if state != "empty":
        result = jin("run", "pkg-test")
        assert result.returncode == (1 if state == "failed" else 0), result.stdout + result.stderr
        if verb == "test-status" and state == "proven":
            for check in ("pkg-type", "pkg-zone", "pkg-validation"):
                result = jin("run", check)
                assert result.returncode == 0, result.stdout + result.stderr
        if verb == "commit-record":
            git("add", ".")
            git("commit", "-qm", "receipts")
    result = tool(verb, *(["HEAD"] if verb == "commit-record" else []))
    assert result.returncode == expected, result.stdout + result.stderr


def test_ccjin_team_stale_jj(jj_workspace, partner_merge):
    binary = shutil.which("ccjin") or str(Path.home() / ".local/bin/ccjin")
    if not os.access(binary, os.X_OK):
        pytest.skip("ccjin is not installed")
    ws, _, jj, tool = jj_workspace
    (ws / "jin.toml").write_text('# team root\n')
    manifest = ws.parent / "team.toml"
    manifest.write_text('[land]\nroot_files = ["jin.toml"]\n')
    partner_merge(ws.parent / "repo", jj)
    result = tool("test", "--key", "one src", "--scope", "src", "--", "true",
                  extra_env={"ZONE_CCJIN": binary, "CODETEAM_TEST_GROUP": "unit", "CODETEAM_MANIFEST": str(manifest)})
    assert result.returncode == 5, result.stdout + result.stderr
    assert "zone-test: REFUSED: this jj folder is stale" in result.stdout
    assert not (ws / "validation/jin").exists()


def test_ccjin_team_marker_is_manifest(jin_team):
    repo, env, tool, _, _ = jin_team
    Path(env["CODETEAM_MANIFEST"]).write_text('[land]\nroot_files = ["tao.toml"]\n')
    result = tool("test", "--key", "one pkg", "--scope", "pkg", "--", "sh", "-c", "touch ran")
    assert result.returncode == 0, result.stdout + result.stderr
    assert (repo / "ran").exists()
    assert list(repo.glob(".test-record*.json"))
    assert "ccjin run " not in result.stdout


@pytest.mark.parametrize("args", [
    pytest.param(("test-one", "."), id="test-one"),
    pytest.param(("test", "--scope", ".", "--", "true"), id="test"),
    pytest.param(("job", "submit", "--class", "dev", "--scope", ".", "--", "true"), id="job-submit"),
])
def test_ccjin_team_refuses_request_whole_integration(fake_owns_team, tmp_path, args):
    tool, log = fake_owns_team({"unit": ["typecheck"], "zone": ["zonetool-zone"]}, group="integration")
    result = tool(*args)
    assert result.returncode == 5, result.stdout + result.stderr
    assert "REFUSED" in result.stderr
    assert not log.exists() or not log.read_text()
    assert not list((tmp_path / "queue").glob("*.json"))
    assert not list((tmp_path / "wo" / "team").rglob(".test-record*"))


@pytest.mark.parametrize("checks,group,folder,target,expected,rc", [
    pytest.param({"unit": ["typecheck", "zonetool-unit"], "zone": ["zonetool-zone"]}, "unit", False, ".",
                 [["status", "--level", "unit", "typecheck", "zonetool-unit", "--json"],
                  ["run", "typecheck", "--json"], ["run", "zonetool-unit", "--json"]], 0, id="owns-unit"),
    pytest.param({"unit": ["typecheck", "zonetool-unit"], "zone": ["zonetool-zone"]}, "integration", False, ".",
                 [["status", "--level", "zone", "zonetool-zone", "--json"],
                  ["status", "--level", "unit", "typecheck", "zonetool-unit", "--json"],
                  ["run", "typecheck", "--json"], ["run", "zonetool-zone", "--json"]], 0, id="owns-integration"),
    pytest.param({"unit": ["typecheck", "zonetool-unit"]}, "integration", False, ".", [], 8, id="missing-zone"),
    # pkg is no zone here (the one lane's path is "."), so test-one runs it as one command check (SPEC-tatertot-stage5
    # §1 names a folder zone by its lane's path; Orc #23915 runs any other folder as the command it names).
    pytest.param({}, "unit", True, "pkg", None, 0, id="non-zone-folder"),
])
def test_ccjin_team_owns_test_one(fake_owns_team, checks, group, folder, target, expected, rc):
    tool, log = fake_owns_team(checks, group, folder, landing=group == "integration")
    result = tool("test-one", target)
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    assert result.returncode == rc, result.stdout + result.stderr
    if rc == 8:
        assert calls == []
    elif expected is None:
        assert len(calls) == 1
        assert calls[0][:6] == ["run", "--json", "--", "env", "CODETEAM_CCJIN_INNER=1", "PYTHONDONTWRITEBYTECODE=1"]
        assert calls[0][-2:] == ["test-one", target]
    else:
        assert calls == expected


@pytest.mark.parametrize("args,expected,empty", [
    pytest.param(("covered",), ["status", "--level", "unit", "typecheck", "zonetool-unit", "--json"], False, id="covered"),
    pytest.param(("commit-record", "HEAD"), ["proven"], False, id="commit-record"),
    pytest.param(("test-status",), ["status", "typecheck", "zonetool-unit", "zonetool-zone", "zonetool-integration",
                                    "zonetool-validation"], False, id="test-status-default"),
    pytest.param(("test-status", "zonetool-zone"), ["status", "zonetool-zone"], False, id="test-status-args"),
    pytest.param(("job", "submit", "--class", "dev", "--key", "one zone", "--", "true"),
                 ["status", "--level", "zone", "zonetool-zone", "--json"], False, id="job-submit-proven"),
    pytest.param(("test-status",), [], True, id="test-status-empty-jin-checks"),
])
def test_ccjin_team_owns_readings(fake_owns_team, tmp_path, args, expected, empty):
    job = args[0] == "job"
    checks = {} if empty else {"unit": ["typecheck", "zonetool-unit"], "zone": ["zonetool-zone"],
                               "integration": ["zonetool-unit", "zonetool-integration"],
                               "validation": ["zonetool-validation"]}
    tool, log = fake_owns_team(checks, group="integration" if job else "unit", proven=job, landing=job)
    result = tool(*args)
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    if empty:
        assert result.returncode == 2, result.stdout + result.stderr
        assert "jin_checks" in result.stdout + result.stderr
        assert calls == []
    elif job:
        assert result.returncode == 0, result.stdout + result.stderr
        assert calls[0] == expected
        assert not list((tmp_path / "queue").glob("*.json"))
    elif args[0] == "commit-record":
        assert result.returncode == 0, result.stdout + result.stderr
        assert "proven" in result.stdout.split()
        assert len(calls) == 1 and calls[0][0] == "proven" and len(calls[0][1]) == 40 and calls[0][2] == "--json"
    else:
        assert calls == [expected]


def test_ccjin_team_run_log(fake_jin_team):
    # The team's manifest lists no lane, so pkg is no zone (SPEC-tatertot-stage5 §1: a session whose lane has no
    # manifest entry keeps the path for a session with no lane) and test-one runs it as one command check, logged
    # like any run.
    tool, log = fake_jin_team
    for count, (made, answered) in enumerate([(1, 0), (0, 1)], start=1):
        result = tool("test-one", "pkg")
        assert result.returncode == 0, result.stdout + result.stderr
        rows = [json.loads(line) for line in log.read_text().splitlines()]
        assert len(rows) == count
        row = rows[-1]
        assert {key: row[key] for key in ("zone", "exit", "runs_made", "runs_answered")} == {
            "zone": "pkg", "exit": 0, "runs_made": made, "runs_answered": answered,
        }
        assert row["words"][:2] == ["run", "--"] and row["words"][-2:] == ["test-one", "pkg"]


def test_ccjin_team_test_one(jin_team):
    repo, _, tool, _, _ = jin_team
    result = tool("test-one", "pkg")
    assert result.returncode == 0, result.stdout + result.stderr
    assert any(line.startswith("ccjin run ") and "pkg-test" in line.split() for line in result.stdout.splitlines())
    assert not list(repo.rglob(".test-record*"))


@pytest.mark.parametrize("proven", [pytest.param(True, id="answered-here"), pytest.param(False, id="budget-refused")])
def test_ccjin_team_job_submit(jin_team, proven):
    repo, env, tool, _, _ = jin_team
    first = tool("test", "--key", "one pkg", "--scope", "pkg", "--", "true")
    assert first.returncode == 0, first.stdout + first.stderr
    if not proven:
        env["ZONE_WHOLE_BUDGET"] = "1"
        (repo / "pkg/mod.py").write_text("value = 1\n# edited\n")
    result = tool("job", "submit", "--class", "dev", "--key", "one pkg", "--scope", "pkg", "--", "true")
    assert result.returncode == (0 if proven else 5), result.stdout + result.stderr
    assert not list(Path(env["CODETEAM_QUEUE_DIR"]).glob("*.json"))
    assert not re.search(r"^\d{8}-\d{6}-[0-9a-f]+$", result.stdout, re.MULTILINE)
    if proven:
        assert "pkg-test  test  proven  answered from receipt " in result.stdout
    else:
        assert "zone-test: REFUSED: this request worktree has used its 1 whole runs of pkg" in result.stdout
        assert "ccjin run " not in result.stdout
        assert json.loads((repo / ".git/codeteam-test-guards.json").read_text())["whole"]["one pkg"] == 1

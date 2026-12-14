"""Receipt selection and evidence in a request folder."""
import json

import pytest
from dan.zone.cmd_commit_record import cmd_commit_record
from dan.zone.cmd_covered import cmd_covered
from dan.zone.cmd_job_submit import cmd_job_submit
from dan.zone.cmd_test_one import cmd_test_one
from dan.zone.cmd_test_run import cmd_test
from dan.zone.cmd_test_status import cmd_test_status


def tool_for(repo):
    commands = {"test": cmd_test, "test-one": cmd_test_one, "commit-record": cmd_commit_record,
                "test-status": cmd_test_status, "covered": cmd_covered}

    def invoke(verb, *args):
        if verb == "job":
            assert args[0] == "submit"
            return repo.run(cmd_job_submit, *args[1:])
        return repo.run(commands[verb], *args)

    return invoke


def records(repo):
    return [name for name in repo.files.list_folder(repo.root) if name.startswith(".test-record")]


@pytest.fixture
def jin_team(fake_team_template):
    repo = fake_team_template()
    return repo, repo.ports.env, tool_for(repo)


@pytest.fixture
def fake_jin_team(fake_team_template):
    repo = fake_team_template(lane="")
    return tool_for(repo), repo


@pytest.fixture
def fake_owns_team(fake_team_template):
    def make(checks, group="unit", folder=False, proven=False, landing=False):
        lane = '[[lanes]]\nname = "zonetool"\npath = "."\nowns = ["zone", "bin"]\n'
        if not folder:
            lane += "jin_checks = { " + ", ".join(f"{level} = {json.dumps(ids)}" for level, ids in checks.items()) + " }\n"
        repo = fake_team_template(lane=lane)
        repo.ports.env.update(CODETEAM_SESSION="zonetool", CODETEAM_OWNS="zone:bin",
                              CODETEAM_TEST_GROUP=group, CODETEAM_ZONE="pkg" if folder else ".")
        if landing:
            repo.ports.env["CODETEAM_LANDING"] = "1"
        if proven:
            repo.ports.jin.run_checks(repo.root, tuple(name for ids in checks.values() for name in ids))
        return tool_for(repo), repo
    return make


@pytest.mark.parametrize("key,expected", [("maintenance.auto", "false"), ("maintenance.autoDetach", "false"),
                                          ("gc.auto", "0"), ("gc.autoDetach", "false")])
def test_team_template_disables_git_maintenance(fake_team_template, key, expected):
    template = fake_team_template.source
    assert template.git.config(template.repo, key) == expected


@pytest.mark.parametrize("copying_fixture", ["fake_jin_team", "fake_owns_team"])
def test_team_copy_excludes_git_lock(request, fake_team_template, copying_fixture):
    template = fake_team_template.source
    lock = ".git/objects/maintenance.lock"
    template.files.ensure_folder(template.root / ".git/objects")
    template.files.write_atomic(template.root / lock, "template lock\n")
    copied = request.getfixturevalue(copying_fixture)
    _, repo = copied({"unit": ["typecheck"]}) if copying_fixture == "fake_owns_team" else copied
    assert not repo.files.exists(repo.root / lock)
    assert repo.read("pkg/jin.toml") == template.read("pkg/jin.toml")


@pytest.mark.parametrize("variables,selected", [
    pytest.param({"CODETEAM_TEST_GROUP": "unit"}, "pkg-test", id="unit"),
    pytest.param({"CODETEAM_TEST_GROUP": "integration"}, "pkg-zone", id="integration"),
    pytest.param({"CODETEAM_TEST_GROUP": "validation"}, "pkg-validation", id="validation"),
    pytest.param({"GROUP": "integration"}, "pkg-zone", id="group-fallback"),
    pytest.param({}, "pkg-test", id="default-unit"),
    pytest.param({"CODETEAM_TEST_GROUP": "validation", "GROUP": "integration"}, "pkg-validation", id="group-precedence"),
])
def test_ccjin_team_test(jin_team, variables, selected):
    repo, env, tool = jin_team
    if selected != "pkg-test":      # a request folder runs a folder outside the unit group only as a landing's run
        env["CODETEAM_LANDING"] = "1"
    env.pop("CODETEAM_TEST_GROUP")
    env.update(variables)
    result = tool("test", "--key", "one pkg", "--scope", "pkg", "--", "sh", "-c", "touch ran; exit 7")
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    assert any(line.startswith("ccjin run ") and selected in line.split() and "--json" not in line for line in lines)
    assert f"{selected}  test  proven  ran " in result.stdout
    assert not repo.files.exists(repo.root / "ran")
    assert not records(repo)
    assert not repo.files.exists(repo.root / ".git/zone-test-commits.jsonl")


@pytest.mark.parametrize("fixed", [pytest.param(False, id="still-failing"), pytest.param(True, id="fixed")])
def test_ccjin_team_failed_pytest_first(jin_team, fixed):
    repo, _, tool = jin_team
    repo.write("pkg/mod.py", "value = 0\n")
    args = ("test", "--key", "one pkg", "--scope", "pkg", "--", "true")
    first = tool(*args)
    assert first.returncode == 1, first.stdout + first.stderr
    if fixed:
        repo.write("pkg/mod.py", "value = 1\n")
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
    repo, _, tool = jin_team
    if state == "failed":
        repo.write("pkg/mod.py", "value = 0\n")
    if state != "empty":
        result = repo.ports.jin.run_checks(repo.root, ("pkg-test",))
        assert result["exit"] == (1 if state == "failed" else 0), result
        if verb == "test-status" and state == "proven":
            for check in ("pkg-type", "pkg-zone", "pkg-validation"):
                result = repo.ports.jin.run_checks(repo.root, (check,))
                assert result["exit"] == 0, result
        if verb == "commit-record":
            repo.git.stage(repo.repo)
            repo.git.commit(repo.repo, "receipts", allow_empty=True)
            repo.ports.jin.commit(repo.root)
    result = tool(verb, *(["HEAD"] if verb == "commit-record" else []))
    assert result.returncode == expected, result.stdout + result.stderr


def test_ccjin_team_marker_is_manifest(jin_team):
    repo, env, tool = jin_team
    repo.files.write_atomic(env["CODETEAM_MANIFEST"], '[land]\nroot_files = ["tao.toml"]\n')
    result = tool("test", "--key", "one pkg", "--scope", "pkg", "--", "sh", "-c", "touch ran")
    assert result.returncode == 0, result.stdout + result.stderr
    assert repo.files.exists(repo.root / "ran")
    assert any(name.endswith(".json") for name in records(repo))
    assert "ccjin run " not in result.stdout


@pytest.mark.parametrize("args", [
    pytest.param(("test-one", "."), id="test-one"),
    pytest.param(("test", "--scope", ".", "--", "true"), id="test"),
    pytest.param(("job", "submit", "--class", "dev", "--scope", ".", "--", "true"), id="job-submit"),
])
def test_ccjin_team_refuses_request_whole_integration(fake_owns_team, tmp_path, args):
    tool, repo = fake_owns_team({"unit": ["typecheck"], "zone": ["zonetool-zone"]}, group="integration")
    result = tool(*args)
    assert result.returncode == 5, result.stdout + result.stderr
    assert "REFUSED" in result.stderr
    assert not repo.ports.jin.calls
    assert not repo.files.exists(repo.ports.queue)
    assert not records(repo)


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
    tool, repo = fake_owns_team(checks, group, folder, landing=group == "integration")
    result = tool("test-one", target)
    calls = repo.ports.jin.calls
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
    pytest.param(("commit-record", "HEAD"), ["status", "typecheck", "zonetool-unit", "--json"], False, id="commit-record"),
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
    tool, repo = fake_owns_team(checks, group="integration" if job else "unit", proven=job or args[0] == "commit-record", landing=job)
    result = tool(*args)
    calls = repo.ports.jin.calls
    if empty:
        assert result.returncode == 2, result.stdout + result.stderr
        assert "jin_checks" in result.stdout + result.stderr
        assert calls == []
    elif job:
        assert result.returncode == 0, result.stdout + result.stderr
        assert calls[0] == expected
        assert not repo.files.exists(repo.ports.queue)
    elif args[0] == "commit-record":
        assert result.returncode == 0, result.stdout + result.stderr
        assert "proven" in result.stdout.split()
        assert calls == [expected]
    else:
        assert calls == [expected]


def test_ccjin_team_run_log(fake_jin_team):
    # The team's manifest lists no lane, so pkg is no zone (SPEC-tatertot-stage5 §1: a session whose lane has no
    # manifest entry keeps the path for a session with no lane) and test-one runs it as one command check, logged
    # like any run.
    tool, repo = fake_jin_team
    # Earlier ccjin versions also reported savings when every check was answered.
    repo.ports.jin.count_cached_runs = True
    log = repo.ports.root / "ledger/reports/ccjin-runs.jsonl"
    for count, (made, answered) in enumerate([(1, 0), (0, 1)], start=1):
        result = tool("test-one", "pkg")
        assert result.returncode == 0, result.stdout + result.stderr
        rows = [json.loads(line) for line in repo.files.read_text(log).splitlines()]
        assert len(rows) == count
        row = rows[-1]
        assert {key: row[key] for key in ("zone", "exit", "runs_made", "runs_answered")} == {
            "zone": "pkg", "exit": 0, "runs_made": made, "runs_answered": answered,
        }
        assert row["words"][:2] == ["run", "--"] and row["words"][-2:] == ["test-one", "pkg"]


def test_ccjin_team_test_one(jin_team):
    repo, _, tool = jin_team
    result = tool("test-one", "pkg")
    assert result.returncode == 0, result.stdout + result.stderr
    assert any(line.startswith("ccjin run ") and "pkg-test" in line.split() for line in result.stdout.splitlines())
    assert not records(repo)

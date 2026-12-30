# codechi:test zit
import json
import shlex
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.landing.folders import validation
from dan.model.process import Result
from dan.landing.checks.proof import request_gate
from dan.landing.folders.zit import _gate
from dan.landing.review.findings import all_findings
from dan.landing.review.records import read_landing_rows
from dan.testing.landing_folders import folder_case


TEST_ID = "tests/unit/test_x.py::test_y"


class RootJin:
    def __init__(self, git, candidate, base_red):
        self.git = git
        self.candidate = candidate
        self.base_red = base_red
        self.calls = []

    def prove(self, root, *, level, base=None, within=None, env=None):
        root = Path(root)
        candidate = root == self.candidate
        commit = None if candidate else self.git.resolve(str(root))
        self.calls.append((root, level, base, commit))
        failed = candidate or self.base_red
        row = {"test": TEST_ID, "result_id": "result-1", "outcome": "fail" if failed else "pass",
               "seconds": 0.0, "answered": True, "disputed": False}
        return {"exit": int(failed), "inventory": 1, "answered": 1, "ran": 0, "remaining": 0,
                "tests": [row], "refusal": None, "findings": [], "feedback": []}


@pytest.fixture
def base_case():
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp/"}, "base": "develop"}
    team.zones = {"app": ["tests/unit"]}
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["src"] = b"base"
    git.working(repo).files["tests/unit/test_x.py"] = b"def test_a(): pass\n"
    git.working(repo).files["tests/unit/test_other.py"] = b"def test_d(): pass\n"
    git.stage(repo)
    base = git.commit(repo, "base")
    git.create_branch(repo, "develop", base)
    git.working(repo).files["src"] = b"zone"
    git.working(repo).files["tests/unit/test_missing.py"] = b"def test_c(): pass\n"
    git.stage(repo)
    tip = git.commit(repo, "zone")
    for folder in (Path("/request"), Path("/zone")):
        ports.files.ensure_folder(folder)
        git.add_worktree(repo, str(folder), tip, detached=True)
    return ports, team, base, tip


@pytest.mark.parametrize("base_red", [True, False], ids=["base-red", "change-red"])
def test_request_gate_base_reds(base_case, base_red, capsys):
    ports, team, _, tip = base_case
    ports.jin = RootJin(ports.git_history, Path("/request"), base_red)
    rec = {"tree": "/request", "wo": "R"}
    for _ in range(2 if base_red else 1):
        try:
            request_gate(ports, team, rec, tip)
            exit_code = None
        except SystemExit as error:
            exit_code = error.code
        assert exit_code == (None if base_red else 1)
    stderr = capsys.readouterr().err
    if not base_red:
        assert "not-joined R" in stderr and TEST_ID in stderr
    rows = list(all_findings(team, ports=ports))
    if base_red:
        assert len(rows) == 1
        assert {key: rows[0][key] for key in ("by", "state", "kind", "where", "zone")} == {
            "by": "base-red", "state": "open", "kind": "test", "where": TEST_ID, "zone": "app"
        }
        assert len(team.notifications) == 1
        recipient, kind, text = team.notifications[0]
        assert (recipient, kind) == ("Coord-app", "REQUEST")
        assert text.startswith(f"FIX-FORWARD {rows[0]['id']} |")
    else:
        assert rows == [] and team.notifications == []
    assert [call[3] for call in ports.jin.calls if call[0] != Path("/request")] == [tip] * (2 if base_red else 1)
    assert all(call[1:3] == ("zut", tip) for call in ports.jin.calls if call[0] == Path("/request"))


@pytest.mark.parametrize("base_red", [True, False], ids=["base-red", "change-red"])
def test_g4_base_reds(base_case, base_red):
    ports, team, base, tip = base_case
    ports.jin = RootJin(ports.git_history, Path("/zone"), base_red)
    for _ in range(2 if base_red else 1):
        assert (_gate(ports, team, Path("/zone"), "app", tip, {}) is None) is base_red
    rows = list(all_findings(team, ports=ports))
    if base_red:
        assert len(rows) == 1
        assert {key: rows[0][key] for key in ("by", "state", "kind", "where", "zone")} == {
            "by": "base-red", "state": "open", "kind": "test", "where": TEST_ID, "zone": "app"
        }
        assert len(team.notifications) == 1
        recipient, kind, text = team.notifications[0]
        assert (recipient, kind) == ("Coord-app", "REQUEST")
        assert text.startswith(f"FIX-FORWARD {rows[0]['id']} |")
    else:
        assert rows == [] and team.notifications == []
    assert [call[3] for call in ports.jin.calls if call[0] != Path("/zone")] == [base] * (2 if base_red else 1)
    assert all(call[1] == "zit" for call in ports.jin.calls if call[0] == Path("/zone"))


@pytest.mark.parametrize("zone_failed,base_failed,new_failed,extra", [
    pytest.param(("a",), ("a",), (), None, id="base-red-only"),
    pytest.param(("a",), ("a",), (), "root-files", id="base-tree-needs-root-files"),
    pytest.param(("b",), (), ("b",), None, id="new-red"),
    pytest.param(("a", "b"), ("a",), ("b",), None, id="both"),
    pytest.param(("a", "d"), ("a",), ("d",), None, id="different-files"),
    pytest.param(("a", "c"), ("a",), ("c",), None, id="file-missing-on-base"),
    pytest.param(("a",), ("a",), (), "PASS", id="regression-unnamed-pass-step"),
    pytest.param(("a",), ("a",), (), "HUNG", id="regression-unnamed-hung-step"),
    pytest.param(("a",), ("a",), (), "alone", id="regression-alone-base-red"),
    pytest.param(("a",), ("a",), (), "same", id="regression-unnamed-hung-same-step"),
    pytest.param(("a",), (), ("a",), "lane-test", id="lane-test-not-narrowed"),
])
def test_g4_make_base_reds(base_case, monkeypatch, zone_failed, base_failed, new_failed, extra):
    ports, team, base, tip = base_case
    team.m["land"]["jin"] = 0
    team.m["lanes"] = [{"name": "app", "test": "make zone-test-one"} if extra in ("same", "lane-test") else {"name": "app"}]
    team.zones["app"] = ["tests/unit", "tests/integration"]
    ports.files.ensure_folder(Path("/zone/tests/integration"))
    ports.files.write(Path("/zone/tests/integration/test_zone.py"), b"def test_z(): pass\n")
    if extra == "root-files":
        team.m["land"]["root_files"] = ["build.conf"]
        for name, content in (("Makefile", b"test-one:\n\ttrue\n"), ("build.conf", b"repo config\n")):
            ports.files.write(team.repo / name, content)
            ports.files.write(Path("/zone") / name, content)
            assert name not in ports.git_history.tree_names(str(team.repo), base)
    if extra in ("PASS", "HUNG"):
        team.zones["app"] = ["tests/first", "tests/second"]
        for path in team.zones["app"]:
            ports.files.ensure_folder(Path("/zone") / path)
            ports.files.write(Path("/zone") / path / "test_a.py", b"def test_a(): pass\n")
        add_worktree = ports.git_history.add_worktree

        def add_with_folders(repo, path, start, **kwargs):
            add_worktree(repo, path, start, **kwargs)
            for root in team.zones["app"]:
                ports.files.ensure_folder(Path(path) / root)

        ports.git_history.add_worktree = add_with_folders
    if extra == "alone":
        team.zones["app"] = ["src", "tests/unit", "tests/integration"]
        ports.git_history.create_branch(str(team.repo), "zone/app", tip)
        ports.history_report = lambda args, cwd: SimpleNamespace(
            stdout=ports.git_history.resolve(str(cwd), args[-1]))
        ports.history.file_list = lambda repo, rev: list(ports.git_history.tree(str(repo), rev))
        ports.proc.programs["git"] = lambda invocation: (
            0, Result(0, (tip + "\n").encode() if invocation.argv[1] == "rev-parse" else b""))
    ids = {name: f"tests/unit/test_x.py::test_{name}" for name in ("a", "b")}
    ids["c"] = "tests/unit/test_missing.py::test_c"
    ids["d"] = "tests/unit/test_other.py::test_d"
    runs = []
    base_invocations = []

    def run(invocation):
        folder = Path(invocation.cwd)
        runs.append((folder, ports.git_history.resolve(str(folder))))
        if folder != Path("/zone"):
            base_invocations.append(invocation)
            if extra == "root-files":
                for name in ("Makefile", "build.conf"):
                    assert ports.files.read_bytes(folder / name) == ports.files.read_bytes(team.repo / name)
        second = extra in ("PASS", "HUNG") and "DIR=tests/second" in invocation.argv[-1]
        failed = () if second else zone_failed if folder == Path("/zone") else base_failed
        verdict = extra if second and folder == Path("/zone") else "FAIL" if failed else "PASS"
        code = 1 if failed or second and folder == Path("/zone") else 0
        key = "second" if second else "app"
        ports.files.ensure_folder(folder)
        ports.files.write(folder / f"{key}.log", "".join(f"FAILED {ids[name]}\n" for name in failed))
        record = folder / f".test-record-{key}.json"
        ports.files.write(record, json.dumps({"key": key, "log": f"{key}.log", "counts": [], "result": verdict}))
        ports.files.set_times(record, (2000000000, 2000000000))
        record_exit = 0 if verdict == "PASS" else 1
        output = f"zone-test: {verdict} (exit {record_exit}); record {record}\n"
        if second and folder == Path("/zone") and verdict == "PASS":
            output += "later command failed\n"
        if extra == "same" and folder == Path("/zone"):
            hung = folder / ".test-record-hung.json"
            ports.files.write(hung, json.dumps({"key": "hung", "log": "hung.log", "counts": [], "result": "HUNG"}))
            ports.files.set_times(hung, (2000000000, 2000000000))
            output += f"zone-test: HUNG (exit 1); record {hung}\n"
        return 0, Result(code, output.encode())

    ports.proc.programs["/bin/sh"] = run
    slow = Mock(wraps=validation.zit_slow_tests)
    monkeypatch.setattr(validation, "zit_slow_tests", slow)
    repeats = 1 if extra else 2 if not new_failed else 1
    for iteration in range(repeats):
        cause = _gate(ports, team, Path("/zone"), "app", tip, {})
        if extra in ("PASS", "HUNG", "same"):
            assert cause == "zone integration steps did not pass"
            assert {folder for folder, _ in runs} == {Path("/zone")}
            return
        if new_failed:
            assert cause is not None
            assert all(ids[name] in cause for name in new_failed)
            assert all(ids[name] not in cause for name in base_failed)
        else:
            assert cause is None
        if extra is None and not new_failed and iteration == 0:
            rows = [row for row in read_landing_rows(team, ports=ports)
                    if row.get("zit") == "zone/app" and "passed" in row]
            assert [(row["commit"], row["tip"], row["passed"]) for row in rows] == [(tip, tip, True)]
            assert [commit for folder, commit in runs if folder == Path("/zone")] == [tip]
            assert [commit for folder, commit in runs if folder != Path("/zone")] == [base]
        if extra == "lane-test":
            assert base_invocations == []
            assert list(all_findings(team, ports=ports)) == []
            assert team.notifications == []
            return
        if extra == "alone":
            rows = [row for row in read_landing_rows(team, ports=ports) if row.get("zit") == "zone/app"]
            assert (rows[-1]["commit"], rows[-1]["passed"]) == (tip, True)
            assert validation.standing_zit_pass(ports, team, "app", tip) == tip

    rows = list(all_findings(team, ports=ports))
    if base_failed:
        assert len(rows) == 1
        assert {key: rows[0][key] for key in ("by", "state", "kind", "where", "zone")} == {
            "by": "base-red", "state": "open", "kind": "test", "where": ids["a"], "zone": "app"
        }
        assert len(team.notifications) == 1
        recipient, kind, text = team.notifications[0]
        assert (recipient, kind) == ("Coord-app", "REQUEST")
        assert text.startswith(f"FIX-FORWARD {rows[0]['id']} |")
    else:
        assert rows == [] and team.notifications == []
    expected_files = {ids[name].split("::", 1)[0] for name in zone_failed if name != "c"}
    selected = [[word for word in shlex.split(invocation.argv[-1]) if word.startswith("DIR=")]
                for invocation in base_invocations]
    assert all(len(words) == 1 for words in selected)
    executions = 1 if extra is None and not new_failed else repeats
    assert sorted(words[0] for words in selected) == sorted(f"DIR={path}" for path in expected_files for _ in range(executions))
    assert all(invocation.argv[-1] != "make zone-test-one" for invocation in base_invocations)
    assert all(invocation.env.get("CODETEAM_TEST_GROUP") == "integration" for invocation in base_invocations)
    assert [commit for folder, commit in runs if folder != Path("/zone")] == [base] * len(base_invocations)
    assert [commit for folder, commit in runs if folder == Path("/zone")] == [tip] * executions
    assert [call.args[2] for call in slow.call_args_list] == [Path("/zone")] * executions

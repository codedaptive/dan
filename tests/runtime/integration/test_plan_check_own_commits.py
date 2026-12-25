# codechi:test zit
import io
import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.runtime.approvals import Approvals
from dan.runtime.planning import Planning


@pytest.mark.parametrize("case,expected,base_file,moves,exit_code,unplanned,outside", [
    pytest.param("partner-commit", ["overlap", "z", "a"], None, None, 0, [], [], id="partner-commit"),
    pytest.param("partner-merge", ["overlap", "z", "a"], None, None, 0, [], [], id="partner-merge"),
    pytest.param("own-commits", ["overlap", "z", "a"], None, None, 0, [], [], id="own-commits"),
    pytest.param("temp-rename-into-owned", ["cli/test_model_switch.py"], None,
                 [("v2/tests/test_model_switch.py", None), ("v2/tests/test_model_switch.py", "cli/test_model_switch.py")],
                 0, [], [], id="temp-rename-into-owned"),
    pytest.param("outside-change", ["other/x"], None, [("other/x", None)], 1, [], ["other/x"], id="outside-change"),
    pytest.param("rename-out", ["cli/a", "other/a"], "cli/a", [("cli/a", "other/a")], 1, [], ["other/a"], id="rename-out"),
    pytest.param("rename-in", ["cli/b", "other/b"], "other/b", [("other/b", "cli/b")], 1, [], ["other/b"], id="rename-in"),
    pytest.param("deleted-inside-paths", ["cli/old.py"], "cli/old.py", [("cli/old.py", "DELETE")],
                 0, [], [], id="deleted-inside-paths"),
    pytest.param("deleted-outside-paths", ["other/old.py"], "other/old.py", [("other/old.py", "DELETE")],
                 1, ["other/old.py"], ["other/old.py"], id="deleted-outside-paths"),
    pytest.param("deleted-in-expanded-only-path", ["dep/old.py"], "dep/old.py", [("dep/old.py", "DELETE")],
                 1, ["dep/old.py"], ["dep/old.py"], id="deleted-in-expanded-only-path"),
    pytest.param("deleted-inside-glob", ["cli/old.py"], "cli/old.py", [("cli/old.py", "DELETE")],
                 0, [], [], id="deleted-inside-glob"),
    pytest.param("added-inside-cut-paths", ["cli/new.py"], None, [("cli/new.py", None)],
                 1, ["cli/new.py"], [], id="added-inside-cut-paths"),
    pytest.param("deleted-whole-zone-cut", ["cli/old.py"], "cli/old.py", [("cli/old.py", "DELETE")],
                 0, [], [], id="deleted-whole-zone-cut"),
    pytest.param("deleted-whole-zone-cut-outside-owns", ["other/old.py"], "other/old.py", [("other/old.py", "DELETE")],
                 1, ["other/old.py"], ["other/old.py"], id="deleted-whole-zone-cut-outside-owns"),
    pytest.param("deleted-cut-paths-absent", ["cli/old.py"], "cli/old.py", [("cli/old.py", "DELETE")],
                 1, ["cli/old.py"], [], id="deleted-cut-paths-absent"),
    pytest.param("deleted-cut-paths-empty", ["cli/old.py"], "cli/old.py", [("cli/old.py", "DELETE")],
                 1, ["cli/old.py"], [], id="deleted-cut-paths-empty"),
    pytest.param("deleted-cut-paths-not-a-list", ["cli/old.py"], "cli/old.py", [("cli/old.py", "DELETE")],
                 1, ["cli/old.py"], [], id="deleted-cut-paths-not-a-list"),
])
def test_plan_check_own_commits_only(init_git_team, tmp_path, case, expected, base_file, moves, exit_code, unplanned, outside):
    _, git, make = init_git_team
    make()
    tree = tmp_path / "repo"
    git("config", "user.name", "Test User")
    git("config", "user.email", "test@example.invalid")
    if base_file:
        (tree / base_file).parent.mkdir(parents=True, exist_ok=True)
        (tree / base_file).write_text("base")
        git("add", base_file)
        git("commit", "-m", "base file")
    base = git("rev-parse", "HEAD")
    git("branch", "zone/cli")
    if case == "partner-merge":
        git("checkout", "-b", "partner")
        (tree / "partner").write_text("partner")
        git("add", "partner")
        git("commit", "-m", "partner", "-m", "Wuji-Request: rwt-other")
        git("checkout", "develop")
    if moves is None:
        for files, message in [(("overlap", "z"), "first"), (("overlap", "a"), "second")]:
            for name in files:
                (tree / name).write_text(message)
            git("add", *files)
            git("commit", "-m", message, "-m", "Wuji-Request: rwt-job")
    else:
        for source, destination in moves:
            if destination is None:
                (tree / source).parent.mkdir(parents=True, exist_ok=True)
                (tree / source).write_text("content")
                git("add", source)
            elif destination == "DELETE":
                git("rm", source)
            else:
                (tree / destination).parent.mkdir(parents=True, exist_ok=True)
                git("mv", source, destination)
            git("commit", "-m", "own change", "-m", "Wuji-Request: rwt-job")
    if case == "partner-commit":
        (tree / "partner").write_text("partner")
        git("add", "partner")
        git("commit", "-m", "partner", "-m", "Wuji-Request: rwt-other")
    elif case == "partner-merge":
        git("merge", "--no-ff", "partner", "-m", "merge partner")
    record = tmp_path / "land/wo/job.json"
    record.parent.mkdir(parents=True)
    record_data = {"tree": str(tree), "zone": "cli", "base": base}
    real_plan = case.startswith("deleted-") or case == "added-inside-cut-paths"
    if real_plan:
        record_data["paths"] = ["cli/", "dep/"]
        cut_paths = {
            "deleted-inside-glob": ["cli/*.py"],
            "deleted-whole-zone-cut": None,
            "deleted-whole-zone-cut-outside-owns": None,
            "deleted-cut-paths-empty": [],
            "deleted-cut-paths-not-a-list": "cli/",
        }
        if case != "deleted-cut-paths-absent":
            record_data["cut_paths"] = cut_paths.get(case, ["cli/"])
    record.write_text(json.dumps(record_data))
    out = io.StringIO()
    ports = SimpleNamespace(files=LocalFiles(), proc=ProcAdapter(), env=dict(os.environ), history=Mock(),
                            stdout=lambda: out, stderr=io.StringIO)
    module = Planning(ports)
    if real_plan:
        Path(Planning.plan_record_path(str(tree))).write_text(json.dumps({"time": "2026-01-01", "files": []}) + "\n")
        module.plan_findings = Mock(wraps=module.plan_findings)
    else:
        module.plan_findings = Mock(return_value=[])
    if moves is None:
        module.plan_walls = Mock(return_value=[])
    else:
        module.runs_ccjin = Approvals.runs_ccjin
        module.plan_walls = Mock(wraps=module.plan_walls)
        land = SimpleNamespace(Team=Mock(return_value=SimpleNamespace(zones={"cli": ["cli/"]})), append_findings=Mock(),
                               g1_outside_walls=lambda team, record, checked: [p for p in checked if not p.startswith("cli/")])
        ports.land_module = Mock(return_value=land)
    team = SimpleNamespace(root=tmp_path, product="demo", manifest=tmp_path / "m.toml", m={"land": {"v55": True}})
    result = module.plan_check(team, "job")
    assert module.plan_findings.call_args.args[0] == expected
    assert module.plan_walls.call_args.args[2] == expected
    assert result == exit_code
    if real_plan:
        assert [tuple(line.split()[:2]) for line in out.getvalue().splitlines() if line.startswith("unplanned-file ")] == [
            ("unplanned-file", path + ":") for path in unplanned
        ]
    if case in {"deleted-inside-paths", "deleted-whole-zone-cut"}:
        assert "cli/old.py" in module.plan_findings.call_args.args[1]
    if moves is not None:
        assert [tuple(line.split()[:2]) for line in out.getvalue().splitlines() if line.startswith("outside-walls ")] == [
            ("outside-walls", path + ":") for path in outside
        ]

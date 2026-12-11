import importlib
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)

cl = importlib.import_module("land-v55-setup").load_entry("cl_tool_check_command", run=None)


@pytest.mark.parametrize("case,code,paths,dirty,expected_exit,recorded", [
    ("clean", 0, [], False, 0, True),
    ("paths", 0, ["pkg/file"], False, 0, False),
    ("dirty", 0, [], True, 0, False),
    ("could-not-run", 3, [], False, 2, True),
], ids=["clean", "paths", "dirty", "could-not-run"])
def test_tool_check_records_request(ccwuji_sandbox, tmp_path, monkeypatch, case, code, paths, dirty,
                                    expected_exit, recorded):
    _, command, _, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ["pkg"], [])
    base = command(repo, "git", "rev-parse", "HEAD")
    (repo / "pkg/file").write_text("request change\n")
    command(repo, "git", "commit", "-am", "request")
    script = tmp_path / "check"
    script.write_text(f'#!/bin/sh\nprintf \'{{"exit":{code},"findings":[]}}\\n\'\nexit {code}\n')
    script.chmod(0o755)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[[lanes]]\nname = "pkg"\npath = "pkg"\n[land]\nv55 = true\n')
    team = cl.Team(manifest)
    team.cfg["check_command"] = [str(script)]
    team.wo_file("W").write_text(json.dumps({"wo": "W", "tree": str(repo), "zone_boundary": base}))
    monkeypatch.chdir(repo)
    file = team.dir / "checks/W.jsonl"
    if not recorded:
        with pytest.raises(SystemExit) as initial:
            cl.cmd_tool_check(team, SimpleNamespace(wo="W", paths=[]))
        assert initial.value.code == 0
    if dirty:
        (repo / "pkg/file").write_text("uncommitted change\n")
    with pytest.raises(SystemExit) as exc:
        cl.cmd_tool_check(team, SimpleNamespace(wo="W", paths=paths))
    assert exc.value.code == expected_exit
    assert file.exists()
    rows = [json.loads(line) for line in file.read_text().splitlines()]
    assert len(rows) == 1
    assert rows[0]["exit"] == (expected_exit if recorded else 0)
    assert rows[0]["tree"] == command(repo, "git", "rev-parse", "HEAD^{tree}")
    assert rows[0]["commit"] == command(repo, "git", "rev-parse", "HEAD")
    assert len(rows[0]["own_diff"]) == 64
    assert rows[0]["time"]


@pytest.mark.parametrize("case,code,report_exit,expected", [
    pytest.param("clean", 0, 0, 0, id="clean"),
    pytest.param("home-command", 0, 0, 0, id="home-command"),
    pytest.param("home-rules", 0, 0, 0, id="home-rules"),
    pytest.param("finding", 1, 1, 1, id="refuse-finding"),
    pytest.param("security", 4, 4, 0, id="pass-4"),
    pytest.param("uncovered", 6, 6, 0, id="pass-6"),
    pytest.param("failure", 3, 3, 2, id="exit-3"),
    pytest.param("mismatch", 1, 4, 2, id="report-mismatch"),
    pytest.param("empty", 0, 0, 2, id="empty-list"),
    pytest.param("string", 0, 0, 2, id="string"),
    pytest.param("mixed", 0, 0, 2, id="mixed-list"),
    pytest.param("dict", 0, 0, 2, id="dict"),
    pytest.param("oserror", 0, 0, 2, id="oserror"),
])
def test_tool_check_command(tmp_path, monkeypatch, capsys, ccwuji_sandbox, case, code, report_exit, expected):
    _, _, _, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ["pkg"], [])
    monkeypatch.setenv("HOME", str(tmp_path))
    cctao_dir = tmp_path / "bin"
    cctao_dir.mkdir()
    cctao_marker = tmp_path / "cctao-ran"
    cctao = cctao_dir / "cctao"
    cctao.write_text(f'#!/bin/sh\nprintf \'%s\\n\' "$@" > "{cctao_marker}"\nprintf \'%s\\n\' \'{{"exit":0,"findings":[]}}\'\n')
    cctao.chmod(0o755)
    monkeypatch.setenv("PATH", f"{cctao_dir}:/usr/bin:/bin")
    manifest = tmp_path / "land-team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[[lanes]]\nname = "pkg"\npath = "pkg"\n[land]\nv55 = true\n')
    team = cl.Team(manifest)
    rules = "tools/temperare/tao.toml"
    team.cfg["check_rules"] = rules
    (team.dir / "wo" / "W.json").write_text(json.dumps({"wo": "W", "tree": str(repo), "zone_boundary": "base-sha"}))
    marker = tmp_path / "invoked.json"
    script = tmp_path / "check-tree"
    script.write_text(f'''#!{sys.executable}
import json, os, sys
with open({str(marker)!r}, "w") as f:
    json.dump({{"cwd": os.getcwd(), "args": sys.argv[1:]}}, f)
report = {{"exit": {report_exit}, "findings": []}}
if {case!r} == "finding":
    report["findings"].append({{"severity": "error", "path": "pkg/a.py", "line": 3, "rule": "q1", "what": sys.argv[4], "kind": "quality"}})
if {case!r} == "uncovered":
    report["covers_nothing"] = [{{"rule": "empty"}}]
print(json.dumps(report))
sys.exit({code})
''')
    script.chmod(0o755)
    command = ["~/check-tree" if case == "home-command" else str(script),
               "--root", ".", "--base", "{base}", "--json", "pre-{base}-{base}"]
    team.cfg["check_command"] = {"empty": [], "string": "a string", "mixed": ["x", 1], "dict": {},
                                 "home-rules": None}.get(case, command)
    if case == "home-rules":
        rules_dir = tmp_path / "rules"
        rules_dir.mkdir()
        (rules_dir / "tao.toml").write_text("")
        team.cfg["check_rules"] = "~/rules/tao.toml"
    attempts = []
    if case == "oserror":
        run = subprocess.run

        def run_external(argv, **kwargs):
            if argv[0] == str(script):
                attempts.append((argv, kwargs))
                raise OSError("cannot execute")
            return run(argv, **kwargs)

        monkeypatch.setattr(cl.subprocess, "run", run_external)
    monkeypatch.chdir(repo)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_tool_check(team, SimpleNamespace(wo="W", paths=["pkg/ignored.py"]))
    output = capsys.readouterr().out
    assert exc.value.code == expected
    if case == "home-rules":
        assert cctao_marker.exists()
        args = cctao_marker.read_text().splitlines()
        assert args[args.index("--rules") + 1] == str(tmp_path / "rules" / "tao.toml")
        assert output == "tool-check: clean\n"
        return
    assert not cctao_marker.exists(), "cctao ran instead of the configured check_command"
    if case in ("empty", "string", "mixed", "dict"):
        assert output.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")
        assert "[land] check_command" in output.splitlines()[-1]
        assert not marker.exists()
    elif case == "oserror":
        assert attempts, "the configured command was not attempted"
        assert attempts[0][1] == {"cwd": repo, "capture_output": True, "text": True}
        assert output.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")
    else:
        assert marker.exists(), "the configured command did not run"
        assert json.loads(marker.read_text()) == {"cwd": str(repo), "args": ["--root", ".", "--base", "base-sha", "--json", "pre-base-sha-base-sha"]}
        if case in ("clean", "home-command"):
            assert output == "tool-check: clean\n"
        elif case == "finding":
            assert "pkg/a.py:3 Reason: q1 base-sha (quality)" in output.splitlines()
            rows = json.loads((team.dir / "findings" / "W.json").read_text())
            assert [(row["id"], row["where"]) for row in rows] == [("W#1", "pkg/a.py:3")]
        elif case == "uncovered":
            assert output.splitlines()[0] == "tools/temperare/tao.toml Reason: empty covers nothing (rule-file)"
            rows = json.loads((team.dir / "findings" / "W.json").read_text())
            assert [(row["id"], row["where"]) for row in rows] == [("W#1", "tools/temperare/tao.toml")]
        elif case == "security":
            assert output.startswith("tool-check: passes with security findings only")
        else:
            assert output.splitlines()[-1].startswith("tool-check: REFUSED: the check could not run: ")

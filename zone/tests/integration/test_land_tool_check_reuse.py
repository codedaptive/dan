# codechi:test zit
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.checks.command import tool_check
from dan.landing.folders import checks
from dan.paths.env_prefix import env_prefix
from dan.program.landing import open_landing
from dan.testing.landing_jobs import isolate


@pytest.fixture
def case(tmp_path, monkeypatch):
    isolate(monkeypatch, checks, "git")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    for key, value in {
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_SSH_COMMAND": "",
    }.items():
        monkeypatch.setenv(key, value)
    top = tmp_path / "request"
    top.mkdir()

    def git(*args):
        return subprocess.run(["git", *args], cwd=top, check=True, capture_output=True, text=True).stdout.strip()

    git("init", "-b", "main")
    (top / "a.py").write_text("value = 0\n")
    (top / "outside.py").write_text("value = 0\n")
    git("add", ".")
    git("commit", "-m", "base")
    base = git("rev-parse", "HEAD")
    (top / "a.py").write_text("value = 1\n")
    git("add", ".")
    git("commit", "-m", "request")
    rules = tmp_path / "tao.toml"
    rules.write_text("")
    version = tmp_path / "version"
    version.write_text("cctao 1.2.3\n")
    state = tmp_path / "state"
    state.write_text("clean")
    count = tmp_path / "count"
    version_count = tmp_path / "version-count"
    slot = tmp_path / "codeteam-slot"
    slot.write_text(
        f"#!{sys.executable}\nimport json, pathlib, sys\n"
        f"version = pathlib.Path({str(version)!r})\n"
        f"state = pathlib.Path({str(state)!r}).read_text()\n"
        f"count = pathlib.Path({str(count)!r})\n"
        f"versions = pathlib.Path({str(version_count)!r})\n"
        "if sys.argv[1:] == ['cctao', '--version']:\n"
        "    with versions.open('a') as f: f.write('version\\n')\n"
        "    print(version.read_text().strip())\n"
        "    sys.exit(0)\n"
        "if sys.argv[1:3] != ['cctao', 'check']: sys.exit(2)\n"
        "with count.open('a') as f: f.write('check\\n')\n"
        "if state == 'failed': sys.exit(2)\n"
        "if state == 'base-failed' and '--added-lines' not in sys.argv:\n"
        "    print(json.dumps({'exit': 5, 'next': 'see the engine output above; --added-lines checks the change without running the base'}))\n"
        "    sys.exit(5)\n"
        "print(json.dumps({'exit': 0, 'findings': []}))\n"
    )
    slot.chmod(0o755)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{top}"\nworktree_root = "{tmp_path}"\nbase = "main"\n[land]\nenabled = true\ncheck_rules = "{rules}"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    team = ports.team(manifest)
    rec = {"wo": "R", "tree": str(top), "zone_boundary": base}
    team.save_wo(rec)
    monkeypatch.setattr(ports, "find_tool", lambda name: (str(slot) if name == "codeteam-slot" else None,
                                                         ("PATH", "home")))
    return SimpleNamespace(top=top, git=git, ports=ports, team=team, rec=rec, rules=rules, version=version,
                           state=state, count=count, version_count=version_count, tmp=tmp_path,
                           record=team.dir / "checks" / "R.jsonl")


@pytest.mark.parametrize("change,checks_expected", [
    pytest.param("unchanged", 1, id="unchanged"),
    pytest.param("own-file", 1, id="own-diff-file"),
    pytest.param("carried", 1, id="carried-own-diff-file"),
    pytest.param("outside-file", 2, id="outside-own-diff"),
    pytest.param("rules", 2, id="rules-changed"),
    pytest.param("version", 2, id="version-changed"),
    pytest.param("failed", 2, id="failed-row"),
])
def test_tool_check_reuses_a_matching_pass(case, capsys, change, checks_expected):
    if change == "failed":
        case.state.write_text("failed")
    assert tool_check(case.ports, case.team, case.top, "R", []) == (2 if change == "failed" else 0)
    first = json.loads(case.record.read_text().splitlines()[0])
    assert first["exit"] == (2 if change == "failed" else 0)
    if change == "rules":
        case.rules.write_text("\n")
    elif change == "version":
        case.version.write_text("cctao 1.2.4\n")
    elif change == "failed":
        case.state.write_text("clean")
    elif change == "carried":
        assert checks.carry_tool_check(case.ports, case.team, case.rec, first)
    capsys.readouterr()
    paths = {"own-file": [str(case.top / "a.py")], "carried": [str(case.top / "a.py")],
             "outside-file": [str(case.top / "outside.py")]}.get(change, [])
    assert tool_check(case.ports, case.team, case.top, "R", paths) == 0
    output = capsys.readouterr().out
    assert ("reused the recorded pass" in output) is (change in ("unchanged", "own-file", "carried"))
    assert len(case.count.read_text().splitlines()) == checks_expected
    rows = [json.loads(line) for line in case.record.read_text().splitlines()]
    assert len(rows) == (2 if change == "carried" else 1 if change == "outside-file" else checks_expected)
    assert rows[-1]["rules_hash"] == ("01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b"
                                          if change == "rules" else
                                          "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
    assert rows[-1]["cctao_version"] == ("cctao 1.2.4" if change == "version" else "cctao 1.2.3")
    assert rows[-1]["added_lines"] is False
    assert len(case.version_count.read_text().splitlines()) == 2


@pytest.mark.parametrize("field,value,expected", [
    pytest.param(None, None, True, id="all-equal"),
    pytest.param("rules_hash", "other", False, id="rules-hash-differs"),
    pytest.param("cctao_version", "other", False, id="version-differs"),
    pytest.param("added_lines", True, False, id="added-lines-differs"),
    pytest.param("key_version", None, False, id="version-unavailable"),
    pytest.param("no_key", None, True, id="no-key"),
])
def test_passing_tool_check_key_matches_every_field(case, field, value, expected):
    row = {"tree": case.git("rev-parse", "HEAD^{tree}"), "exit": 0,
           "rules_hash": "hash", "cctao_version": "cctao 1.2.3", "added_lines": False}
    key = {name: row[name] for name in ("rules_hash", "cctao_version", "added_lines")}
    if field == "key_version":
        key["cctao_version"] = value
    elif field not in (None, "no_key"):
        row[field] = value
    case.record.parent.mkdir(parents=True, exist_ok=True)
    case.record.write_text(json.dumps(row) + "\n")
    if field == "no_key":
        result = checks.passing_tool_check(case.ports, case.team, case.rec)
    else:
        result = checks.passing_tool_check(case.ports, case.team, case.rec, key=key)
    assert result == (row if expected else None)


def test_check_command_is_never_reused(case, capsys):
    script = case.tmp / "command.py"
    script.write_text(f"import json\nwith open({str(case.count)!r}, 'a') as f: f.write('check\\n')\n"
                      "print(json.dumps({'exit': 0, 'findings': []}))\n")
    case.team.m["land"]["check_command"] = [sys.executable, str(script)]
    for _ in range(2):
        assert tool_check(case.ports, case.team, case.top, "R", []) == 0
        assert "reused the recorded pass" not in capsys.readouterr().out
    assert case.count.read_text().splitlines() == ["check", "check"]
    rows = [json.loads(line) for line in case.record.read_text().splitlines()]
    assert len(rows) == 2
    assert all(not {"rules_hash", "cctao_version", "added_lines"} & row.keys() for row in rows)


@pytest.mark.parametrize("first_bad", [pytest.param(False, id="after-clean"), pytest.param(True, id="first-run")])
def test_syntax_error_is_never_passed_by_reuse(case, capsys, first_bad):
    script = case.tmp / "syntax.py"
    script.write_text(
        "import json, pathlib, subprocess, sys\n"
        "paths = subprocess.check_output(['git', 'ls-files', '*.py'], text=True).splitlines()\n"
        "for path in paths:\n"
        "    try:\n"
        "        compile(pathlib.Path(path).read_text(), path, 'exec')\n"
        "    except SyntaxError as e:\n"
        "        print(json.dumps({'exit': 1, 'findings': [{'severity': 'error', 'kind': 'quality', "
        "'rule': 'py-syntax', 'what': 'syntax error', 'path': path, 'line': e.lineno}]}))\n"
        "        sys.exit(1)\n"
        "print(json.dumps({'exit': 0, 'findings': []}))\n"
    )
    case.team.m["land"]["check_command"] = [sys.executable, str(script)]
    if not first_bad:
        assert tool_check(case.ports, case.team, case.top, "R", []) == 0
        assert json.loads(case.record.read_text().splitlines()[-1])["exit"] == 0
    (case.top / "a.py").write_text("def broken(:\n")
    case.git("add", "a.py")
    case.git("commit", "-m", "syntax error")
    capsys.readouterr()
    for _ in range(2):
        assert tool_check(case.ports, case.team, case.top, "R", []) == 0
        output = capsys.readouterr().out
        assert "a.py:1 Reason: py-syntax" in output
        assert "reused the recorded pass" not in output
    rows = [json.loads(line) for line in case.record.read_text().splitlines()]
    assert len(rows) == (2 if first_bad else 3)


@pytest.mark.parametrize("mode", [pytest.param("base-failed", id="added-lines"),
                                  pytest.param("empty-diff", id="no-files")])
def test_tool_check_records_the_judging_mode(case, mode):
    if mode == "base-failed":
        case.state.write_text("base-failed")
    else:
        case.git("rm", "a.py")
        case.git("commit", "-m", "delete file")
    assert tool_check(case.ports, case.team, case.top, "R", []) == 0
    row = json.loads(case.record.read_text().splitlines()[0])
    if mode == "base-failed":
        assert row["mode"] == "own-tree: base did not build"
        assert row["rules_hash"] == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        assert row["cctao_version"] == "cctao 1.2.3"
        assert row["added_lines"] is True
        assert case.count.read_text().splitlines() == ["check", "check"]
        assert case.version_count.read_text().splitlines() == ["version"]
    else:
        assert row["mode"] == "own diff: no file to check"
        assert not {"rules_hash", "cctao_version", "added_lines"} & row.keys()
        assert not case.count.exists()

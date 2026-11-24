"""Attribute G7 failures using complete or incomplete CodeGraph callee answers. unowned_failure, _path_ranges and
failing_test_callees run for real; the CLI (subprocess.run, shutil.which), the index checks (os, index_root),
function_ranges, squash_hunks and the team and zone lookups are faked."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def attribution(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "ssh.sock"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    loader = importlib.machinery.SourceFileLoader("callees_codeteam_land", str(ROOT / "bin/codeteam-land"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    cl = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, loader.name, cl)
    loader.exec_module(cl)

    team = SimpleNamespace(repo=tmp_path / "repo", zones={}, notify=Mock())
    rec = {"batch": [
        {"change_id": "A", "commit": "CA", "changed": ["tests/test.py"]},
        {"change_id": "B", "commit": "CB", "changed": ["app/21.py"]},
    ]}
    hunks = {"CA": {"tests/test.py": [(100, 100)]}, "CB": {"app/21.py": [(21, 21)]}}
    monkeypatch.setattr(cl, "index_root", Mock(return_value=tmp_path))
    monkeypatch.setattr(cl, "os", SimpleNamespace(path=SimpleNamespace(lexists=Mock(return_value=True))))
    monkeypatch.setattr(cl.shutil, "which", Mock(return_value="/fake/codegraph"))
    monkeypatch.setattr(cl, "function_ranges", Mock(side_effect=lambda team, folder, path, line: [("fn", line, line)]))
    monkeypatch.setattr(cl, "squash_hunks", Mock(side_effect=lambda team, commit: hunks[commit]))
    monkeypatch.setattr(cl, "landing_members", Mock(side_effect=lambda rec: rec["batch"]))
    monkeypatch.setattr(cl, "owning_zone", Mock(return_value=None))
    monkeypatch.setattr(cl, "zone_coordinator", Mock(return_value="orc-session"))
    run = Mock()
    monkeypatch.setattr(cl.subprocess, "run", run)
    return cl, team, tmp_path, rec, run


def answer(definitions, **overrides):
    callees = [callee for definition in definitions for callee in definition["callees"]]
    payload = {"definitions": definitions, "callees": callees, "total": len(callees),
               "limit": 10000, "truncated": False}
    payload.update(overrides)
    return json.dumps(payload)


def test_complete_answer_attributes_twenty_first_callee(attribution):
    cl, team, folder, rec, run = attribution
    callees = [{"filePath": f"app/{i}.py", "startLine": i} for i in range(1, 22)]
    run.return_value = SimpleNamespace(returncode=0, stdout=answer([
        {"callees": callees, "total": 21, "truncated": False},
    ]))
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed") == ["B"]
    team.notify.assert_not_called()


@pytest.mark.parametrize("count, total, truncated, overrides", [
    (20, 21, False, {}),
    (20, 20, True, {}),
    (21, 21, False, {"truncated": True}),
    (21, 21, False, {"total": 22}),
], ids=["short-list", "truncated-flag", "top-level-truncated", "top-level-short-list"])
def test_incomplete_answer_attributes_stack_frame_files(attribution, capsys, count, total, truncated, overrides):
    cl, team, folder, rec, run = attribution
    callees = [{"filePath": f"app/{i}.py", "startLine": i} for i in range(1, count + 1)]
    run.return_value = SimpleNamespace(returncode=0, stdout=answer([
        {"callees": callees, "total": total, "truncated": truncated},
    ], **overrides))
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed") == ["A"]
    assert capsys.readouterr().out == f"no CodeGraph index in {folder}: matched on the failure's stack frames alone\n"
    team.notify.assert_not_called()


@pytest.mark.parametrize("include_on_path, tied, outside_function, expected, unmatched", [
    (True, False, False, {"A": ["lib/path.py:2 failed"]}, []),
    (True, True, False, {"B": ["lib/path.py:2 failed"]}, []),
    (False, True, False, {}, ["lib/path.py:2 failed"]),
    (False, True, True, {}, ["lib/path.py:2 failed"]),
], ids=["owner-zone-squash-first", "no-owner-on-path", "no-owner-folder-neighbour-unmatched", "no-owner-same-file-outside-function"])
def test_failing_members_owner_then_changed_lines(tmp_path, monkeypatch, include_on_path, tied, outside_function, expected, unmatched):
    setup = importlib.import_module("land-v55-setup")
    cl = setup.land_module(monkeypatch, tmp_path, "path_attribution_codeteam_land")
    repo = tmp_path / "repo"
    repo.mkdir()
    setup.git_out(repo, "init", "-q", "-b", "main")
    (repo / "lib").mkdir()
    (repo / "lib/path.py").write_text("def failure():\n    return 0\n\nVALUE = 0\n")
    (repo / "lib/near.py").write_text("def nearby():\n    return 0\n")
    setup.git_out(repo, "add", ".")
    setup.git_out(repo, "commit", "-qm", "base")
    (repo / "lib/path.py").write_text("def failure():\n    return 1\n\nVALUE = 0\n")
    setup.git_out(repo, "commit", "-qam", "on path")
    on_path = setup.git_out(repo, "rev-parse", "HEAD")
    (repo / "lib/near.py").write_text("def nearby():\n    return 1\n")
    setup.git_out(repo, "commit", "-qam", "nearby")
    nearby = setup.git_out(repo, "rev-parse", "HEAD")
    (repo / "lib/path.py").write_text("def failure():\n    return 1\n\nVALUE = 1\n")
    setup.git_out(repo, "commit", "-qam", "outside function")
    outside = setup.git_out(repo, "rev-parse", "HEAD")
    index = repo / ".codegraph"
    index.mkdir()
    with sqlite3.connect(index / "codegraph.db") as db:
        db.execute("CREATE TABLE nodes (kind TEXT, name TEXT, start_line INTEGER, end_line INTEGER, file_path TEXT)")
        db.execute("INSERT INTO nodes VALUES ('function', 'failure', 1, 2, 'lib/path.py')")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\norchestrator = "Orc-Codeteam-jj"\n'
                        '[[lanes]]\nname = "lib"\npath = "lib"\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    if tied:
        team.zones["other"] = ["lib"]
    members = [{"change_id": "A", "zone": "lib", "commit": nearby, "changed": ["lib/near.py"]}]
    if include_on_path:
        members.append({"change_id": "B", "zone": "other", "commit": on_path, "changed": ["lib/path.py"]})
    if outside_function:
        members.append({"change_id": "C", "zone": "other", "commit": outside, "changed": ["lib/path.py"]})
    real_run = subprocess.run
    monkeypatch.setattr(cl.shutil, "which", lambda command: "/fake/codegraph")

    def run(argv, **kwargs):
        if argv[0] == cl.CG:
            return SimpleNamespace(returncode=0, stdout=answer([{"callees": [], "total": 0, "truncated": False}]))
        return real_run(argv, **kwargs)

    monkeypatch.setattr(cl.subprocess, "run", run)
    assert cl.failing_members(team, repo, {"batch": members}, ["lib/path.py:2 failed"]) == (expected, unmatched)

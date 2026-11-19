"""Attribute G7 failures using complete or incomplete CodeGraph callee answers. unowned_failure, _path_ranges and
failing_test_callees run for real; the CLI (subprocess.run, shutil.which), the index checks (os, index_root),
function_ranges, squash_hunks and the team and zone lookups are faked."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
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


@pytest.mark.parametrize(("total", "truncated"), [(21, False), (20, True)], ids=["short-list", "truncated-flag"])
def test_incomplete_answer_attributes_stack_frame_files(attribution, capsys, total, truncated):
    cl, team, folder, rec, run = attribution
    callees = [{"filePath": f"app/{i}.py", "startLine": i} for i in range(1, 21)]
    run.return_value = SimpleNamespace(returncode=0, stdout=answer([
        {"callees": callees, "total": total, "truncated": truncated},
    ]))
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed") == ["A"]
    assert capsys.readouterr().out == f"no CodeGraph index in {folder}: matched on the failure's stack frames alone\n"
    team.notify.assert_not_called()


@pytest.mark.parametrize("overrides", [{"truncated": True}, {"total": 22}],
                         ids=["top-level-truncated", "top-level-short-list"])
def test_incomplete_top_level_attributes_stack_frame_files(attribution, capsys, overrides):
    cl, team, folder, rec, run = attribution
    callees = [{"filePath": f"app/{i}.py", "startLine": i} for i in range(1, 22)]
    run.return_value = SimpleNamespace(returncode=0, stdout=answer([
        {"callees": callees, "total": 21, "truncated": False},
    ], **overrides))
    assert cl.unowned_failure(team, folder, rec, "tests/test.py:3 failed") == ["A"]
    assert capsys.readouterr().out == f"no CodeGraph index in {folder}: matched on the failure's stack frames alone\n"
    team.notify.assert_not_called()

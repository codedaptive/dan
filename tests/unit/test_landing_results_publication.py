# codechi:test zit
import json
import re
from datetime import datetime

import pytest
from dan.landing.checks.g7 import cmd_g7_run
from dan.landing.land_files import LANDING_FILE
from dan.landing.landing.membership import landing_members
from dan.landing.publication.gate import publish
from dan.landing.records.evidence import record_publish_evidence
from dan.model.process import Result
from dan.testing.wujiflow import approved_landing, history_store, joined_request
from dan.wujiflow.api import Workflow
from landing_cases import case


@pytest.mark.parametrize("status,outcome,exit_code", [(0, "pass", 0), (1, "fail", 3)], ids=["pass", "fail"])
def test_cmd_g7_run_result(case, status, outcome, exit_code):
    ports, team = case
    team.m["land"]["jin"] = 0
    ports.proc.programs["/bin/sh"] = lambda call: (0, Result(status))
    ports.proc.programs["git"] = lambda call: (
        0, Result(0, b"tip\n" if call.argv[1:] == ("rev-parse", f"refs/heads/{team.integration}") else b"other\n")
    )
    team.save_record(team.dir / LANDING_FILE, {"time": "waiting", "g7": [{"step": "check", "command": "check"}]})
    path = team.root / "results/integration.jsonl"
    ports.files.ensure_folder(path.parent)
    seed = {"id": "earlier-id", "name": "earlier", "outcome": "pass", "revision": "old", "scope": "integration",
            "at": "1970-01-01T00:01:39Z", "actor": "codeteam-land", "evidence": []}
    ports.files.write_text(path, json.dumps(seed) + "\n")
    with pytest.raises(SystemExit) as stopped:
        cmd_g7_run(ports, team, None)
    assert stopped.value.code == exit_code
    log = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
    assert len(log) == 1
    assert datetime.fromisoformat(log[0]["time"]).timestamp() == 100
    assert log[0] == {"time": log[0]["time"], "result": "g7-passed", "outcome": outcome, "commit": "tip"}
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()]
    assert len(rows) == 2 and rows[0] == seed
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids))
    assert all(isinstance(row["id"], str) and re.fullmatch(r"[a-z0-9-]{1,40}", row["id"])
               and row["id"].startswith(row["name"] + "-") for row in rows)
    rows[-1].pop("id")
    assert rows[-1] == {"name": "g7-passed", "outcome": outcome, "revision": "tip", "scope": "integration",
                        "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land",
                        "evidence": [f"land/landed.log@{log[0]['time']}"]}


@pytest.mark.parametrize("passed,comments,no_new_failure,name", [
    (False, True, False, "comments-only"),
    (False, False, True, "g7-no-new-failure"),
    (True, False, False, "g7-passed"),
], ids=["comments-only", "no-new-failure", "g7-passed"])
def test_record_publish_evidence_result(case, passed, comments, no_new_failure, name):
    ports, team = case
    team.m["land"]["jin"] = 0
    ports.landing_members = landing_members
    ports.history.wuji.trees["tip"] = {}
    ports.proc.programs["git"] = lambda call: (
        0, Result(0, b"tip\n" if call.argv[1:] == ("rev-parse", f"refs/heads/{team.integration}") else b"other\n")
    )
    path = team.root / "results/integration.jsonl"
    ports.files.ensure_folder(path.parent)
    seed = {"id": "earlier-id", "name": "earlier", "outcome": "pass", "revision": "old", "scope": "integration",
            "at": "1970-01-01T00:01:39Z", "actor": "codeteam-land", "evidence": []}
    ports.files.write_text(path, json.dumps(seed) + "\n")
    record_publish_evidence(ports, team, {"change_id": "A", "zone": "a", "commit": "C"}, passed, comments, no_new_failure)
    assert ports.history.wuji.evidence == {"tip": {name}}
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()]
    assert len(rows) == 2 and rows[0] == seed
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids))
    assert all(isinstance(row["id"], str) and re.fullmatch(r"[a-z0-9-]{1,40}", row["id"])
               and row["id"].startswith(row["name"] + "-") for row in rows)
    log = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
    assert len(log) == 1
    assert datetime.fromisoformat(log[0]["time"]).timestamp() == 100
    assert log[0] == {"time": log[0]["time"], "result": name, "outcome": "pass", "commit": "tip"}
    rows[-1].pop("id")
    assert rows[-1] == {"name": name, "outcome": "pass", "revision": "tip", "scope": "integration",
                        "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land",
                        "evidence": [f"land/landed.log@{log[0]['time']}"]}


def test_publish_jin_result(case):
    ports, team = case
    git = ports.git_history
    git.init(str(team.repo))
    wuji = history_store(git, team.repo, {"a/file": "base\n"}, remote=False)
    wuji.initialize(team.repo, "main", team.integration, {"a": ["a"]})
    git.set_config(team.repo, "codeteam.publishPush", "false")
    joined_request(wuji, team.repo)
    squash = wuji.squash(team.repo, "a")["commit"]
    tip = approved_landing(wuji, team.repo, squash)
    base = git.resolve(team.repo, "main")
    ports.history = Workflow(git, git, wuji, ports.files, ports.clock, ports.proc, lambda: "", lambda: (1, ""), team.root, {})
    ports.proc.programs["git"] = lambda call: (0, Result(0, (tip + "\n").encode()))
    rec = {"change_id": "A", "zone": "a", "commit": squash, "g7_tested": tip, "result_ids": ["proof"]}
    assert publish(ports, team, rec, team.repo, base, recheck=True, passed=True, comments=False, no_new_failure=False) == ([], None, tip)
    log = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
    assert len(log) == 1
    assert datetime.fromisoformat(log[0]["time"]).timestamp() == 100
    assert log[0] == {"time": log[0]["time"], "result": "ccjin-proven", "outcome": "pass", "commit": tip}
    path = team.root / "results/integration.jsonl"
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()]
    assert len(rows) == 1
    result_id = rows[0].pop("id")
    assert isinstance(result_id, str) and re.fullmatch(r"[a-z0-9-]{1,40}", result_id) and result_id.startswith("ccjin-proven-")
    assert rows == [{"name": "ccjin-proven", "outcome": "pass", "revision": tip, "scope": "integration",
                     "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land", "evidence": [f"land/landed.log@{log[0]['time']}"]}]

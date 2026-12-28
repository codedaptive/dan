# codechi:test zit
import json
import os
import re
import subprocess
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.approval.accept import cmd_approve
from dan.landing.approval.retention import save_kept_approval
from dan.landing.approval.send_back import cmd_send_back
from dan.landing.approval.storage import save_approval
from dan.landing.land_files import LANDING_FILE
from dan.landing.landing.membership import approve_docs_seat
from dan.landing.shared.commands import die
from dan.model.process import Result
from dan.program.landing import landing_ports
from dan.testing.wujiflow import history_store, joined_request, saved_request
from dan.wujiflow.api import Workflow


@pytest.mark.parametrize("prior", ["previous", "sent-back", "none", "with-fix", "rework"])
def test_cmd_approve_result(landing_case, prior):
    ports, team = landing_case
    team.m = {"land": {"enabled": True}}
    team.zones = {"a": ["a"]}
    git = ports.git_history
    git.init(str(team.repo))
    wuji = history_store(git, team.repo, {"a/file": "base\n"}, remote=False)
    wuji.initialize(team.repo, "main", team.integration, {"a": ["a"]})
    joined_request(wuji, team.repo)
    commit = wuji.squash(team.repo, "a")["commit"]
    ports.history = Workflow(git, git, wuji, ports.files, ports.clock, ports.proc, lambda: "", lambda: (1, ""), team.root, {})
    if prior == "with-fix":
        saved_request(wuji, team.repo, name="fix", path="a/file", text="fixed\n")
        fix_tip = git.resolve(team.repo, "refs/heads/req/a/fix")
        source = git.trailer(team.repo, commit, "Wuji-Squash-Of")

        def git_result(call):
            if call.argv[1] == "rev-parse":
                return 0, Result(0, (fix_tip + "\n").encode())
            if "--is-ancestor" in call.argv:
                return 0, Result(0)
            return 0, Result(0, (source + "\n").encode())

        ports.proc.programs["git"] = git_result
    else:
        ports.proc.programs["git"] = lambda call: (0, Result(0, b":100644 100644 a b M\0README.md\0"))
    path = team.root / "results/a.jsonl"
    ports.files.ensure_folder(path.parent)
    seeds = []
    if prior in ("previous", "sent-back", "rework"):
        revision = commit if prior == "sent-back" else "P"
        seed = {"id": "approval-sent" if prior == "sent-back" else "approval-old", "name": "approval",
                "outcome": "fail" if prior == "sent-back" else "pass", "revision": revision, "scope": "a",
                "at": "1970-01-01T00:01:39Z", "actor": "kong",
                "evidence": ["land/sent-back/change.json" if prior == "sent-back" else "land/approvals/P.json"]}
        seeds.append(seed)
        ports.files.write_text(path, json.dumps(seed) + "\n")
    if prior in ("previous", "rework"):
        ports.files.ensure_folder(team.dir / "approvals")
        team.save_record(team.dir / "approvals/P.json", {"commit_id": "P", "zone": "a", "how": "review"})
    if prior == "rework":
        team.save_record(team.dir / LANDING_FILE, {"change_id": "change", "zone": "a", "commit": "P"})
    cmd_approve(ports, team, SimpleNamespace(change=commit, commit=commit, with_fix="fix" if prior == "with-fix" else None))
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()]
    assert len(rows) == len(seeds) + 1 + (prior == "rework") and rows[:len(seeds)] == seeds
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids))
    assert all(isinstance(row["id"], str) and re.fullmatch(r"[a-z0-9-]{1,40}", row["id"])
               and row["id"].startswith(row["name"] + "-") for row in rows)
    if prior == "rework":
        rows[1].pop("id")
        assert rows[1] == {"name": "approval", "outcome": "fail", "revision": "P", "scope": "a",
                           "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land",
                           "evidence": [f"land/approvals/{commit}.json"], "supersedes": "approval-old"}
    rows[-1].pop("id")
    assert rows[-1] == {"name": "approval", "outcome": "held" if prior == "with-fix" else "pass", "revision": commit, "scope": "a",
                        "at": "1970-01-01T00:01:40Z", "actor": "kong",
                        "evidence": [f"land/approvals/{commit}.json"],
                        **({"supersedes": "approval-old" if prior == "rework" else seeds[0]["id"]} if seeds else {})}


def test_approve_docs_seat_result(landing_case):
    ports, team = landing_case
    ports.proc.programs["git"] = lambda call: (0, Result(0, b":100644 100644 a b M\0README.md\0"))
    approve_docs_seat(ports, team, "docs:follow", SimpleNamespace(commit_id="C", change_id="change"))
    rows = [json.loads(line) for line in ports.files.read_text(team.root / "results/docs:follow.jsonl").splitlines()]
    assert len(rows) == 1
    result_id = rows[0].pop("id")
    assert isinstance(result_id, str) and re.fullmatch(r"[a-z0-9-]{1,40}", result_id) and result_id.startswith("approval-")
    assert rows == [{"name": "approval", "outcome": "pass", "revision": "C", "scope": "docs:follow",
                     "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land", "evidence": ["land/approvals/C.json"]}]


def test_approve_docs_seat_ready(tmp_path):
    ports = landing_ports(Path(__file__).resolve().parents[2] / "bin")
    ports.die = partial(die, ports)
    team = RequestTeam(ports, tmp_path / "team")
    team.m = {"assistants": [{"name": "builder", "agent": "integration-builder"}],
              "lanes": [{"name": "web", "deps": []}]}
    team.zones = {"web": ["web/**"]}
    env = {"PATH": os.defpath, "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
    ports.environment = lambda: env.copy()

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                               "-c", "core.hooksPath=/dev/null", *args], cwd=team.repo, env=env,
                              check=True, capture_output=True, text=True).stdout.strip()

    git("-c", "init.templateDir=", "init")
    (team.repo / "README.md").write_text("base\n")
    git("add", "README.md")
    git("commit", "-m", "base")
    changed = team.repo / "web/file.py"
    changed.parent.mkdir(parents=True, exist_ok=True)
    changed.write_text("changed\n")
    git("add", "web/file.py")
    git("commit", "-m", "squash")
    commit = git("rev-parse", "HEAD")
    approve_docs_seat(ports, team, "docs:follow", SimpleNamespace(commit_id=commit, change_id="change"))
    assert team.notifications == [(
        "builder", "READY", f"approved change from zone/docs:follow at {commit}: "
        "it crosses zones: it may wait for a squash about to be approved"
    )]


def test_cmd_send_back_result(landing_case):
    ports, team = landing_case
    team.m = {"land": {"enabled": True}}
    team.zones = {"a": ["a"]}
    git = ports.git_history
    git.init(str(team.repo))
    wuji = history_store(git, team.repo, {"a/file": "base\n"}, remote=False)
    wuji.initialize(team.repo, "main", team.integration, {"a": ["a"]})
    joined_request(wuji, team.repo)
    commit = wuji.squash(team.repo, "a")["commit"]
    ports.history = Workflow(git, git, wuji, ports.files, ports.clock, ports.proc, lambda: "", lambda: (1, ""), team.root, {})
    change = git.trailer(team.repo, commit, "Wuji-Change-Id")
    ports.proc.programs["git"] = lambda call: (0, Result(1))
    ports.files.ensure_folder(team.dir / "approvals")
    team.save_record(team.dir / "approvals/P.json", {"commit_id": "P", "zone": "a", "how": "review"})
    path = team.root / "results/a.jsonl"
    ports.files.ensure_folder(path.parent)
    seed = {"id": "approval-old", "name": "approval", "outcome": "pass", "revision": "P", "scope": "a",
            "at": "1970-01-01T00:01:39Z", "actor": "kong", "evidence": ["land/approvals/P.json"]}
    ports.files.write_text(path, json.dumps(seed) + "\n")
    cmd_send_back(ports, team, SimpleNamespace(change=commit, commit=commit, finding=[("a/file:1", "1", "wrong")]))
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()]
    assert len(rows) == 3 and rows[0] == seed
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids))
    assert all(isinstance(row["id"], str) and re.fullmatch(r"[a-z0-9-]{1,40}", row["id"])
               and row["id"].startswith(row["name"] + "-") for row in rows)
    for row in rows[1:]:
        row.pop("id")
    assert rows[1:] == [
        {"name": "approval", "outcome": "fail", "revision": commit, "scope": "a",
         "at": "1970-01-01T00:01:40Z", "actor": "kong",
         "evidence": [f"land/sent-back/{change}.json"], "supersedes": "approval-old"},
        {"name": "approval", "outcome": "fail", "revision": "P", "scope": "a",
         "at": "1970-01-01T00:01:40Z", "actor": "kong",
         "evidence": [f"land/sent-back/{change}.json"], "supersedes": "approval-old"},
    ]


@pytest.mark.parametrize("how,prior_id,outcome,write", [
    ("re-record", "approval-old", "pass", True),
    ("re-record", "approval-old", "pass", False),
    ("re-record-fix", "approval-held", "held", True),
], ids=["carry", "result-disabled", "fold-held-fix"])
def test_save_kept_approval_result(landing_case, how, prior_id, outcome, write):
    ports, team = landing_case
    ports.save_approval = partial(save_approval, ports)
    ports.output = print
    ports.files.ensure_folder(team.dir / "approvals")
    team.save_record(team.dir / "approvals/P.json", {"commit_id": "P", "zone": "a", "how": "review"})
    path = team.root / "results/a.jsonl"
    ports.files.ensure_folder(path.parent)
    seed = {"id": prior_id, "name": "approval", "outcome": outcome, "revision": "P", "scope": "a",
            "at": "1970-01-01T00:01:39Z", "actor": "kong", "evidence": ["land/approvals/P.json"]}
    ports.files.write_text(path, json.dumps(seed) + "\n")
    save_kept_approval(ports, team, "a", "change", "C", (how, "P"), "P", **({} if write else {"result": False}))
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()]
    assert len(rows) == 1 + int(write) and rows[0] == seed
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids))
    assert all(isinstance(row["id"], str) and re.fullmatch(r"[a-z0-9-]{1,40}", row["id"])
               and row["id"].startswith(row["name"] + "-") for row in rows)
    if write:
        rows[-1].pop("id")
        assert rows[-1] == {"name": "approval", "outcome": "pass", "revision": "C", "scope": "a",
                            "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land",
                            "evidence": ["land/approvals/C.json"], "supersedes": prior_id}


@pytest.mark.parametrize("how,revoked", [("review", True), ("re-record", False)])
def test_save_approval_rework_result(landing_case, how, revoked):
    ports, team = landing_case
    ports.files.ensure_folder(team.dir / "approvals")
    team.save_record(team.dir / "approvals/C1.json", {"commit_id": "C1", "zone": "a", "how": "review"})
    team.save_record(team.dir / LANDING_FILE, {"change_id": "change", "zone": "a", "commit": "C1"})
    path = team.root / "results/a.jsonl"
    ports.files.ensure_folder(path.parent)
    seed = {"id": "approval-landed", "name": "approval", "outcome": "pass", "revision": "C1", "scope": "a",
            "at": "1970-01-01T00:01:39Z", "actor": "kong", "evidence": ["land/approvals/C1.json"]}
    ports.files.write_text(path, json.dumps(seed) + "\n")
    save_approval(ports, team, "a", "C2", how, "C1")
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()]
    assert len(rows) == 1 + int(revoked) and rows[0] == seed
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids))
    assert all(isinstance(row["id"], str) and re.fullmatch(r"[a-z0-9-]{1,40}", row["id"])
               and row["id"].startswith(row["name"] + "-") for row in rows)
    if revoked:
        rows[-1].pop("id")
        assert rows[-1] == {"name": "approval", "outcome": "fail", "revision": "C1", "scope": "a",
                            "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land",
                            "evidence": ["land/approvals/C2.json"], "supersedes": "approval-landed"}

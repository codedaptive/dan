import json
from types import SimpleNamespace

from dan.landing.approval.accept import cmd_approve
from dan.landing.approval.send_back import cmd_send_back
from dan.landing.landing.membership import approve_docs_seat
from dan.model.process import Result
from dan.testing.wujiflow import history_store, joined_request
from dan.wujiflow.api import Workflow


def test_cmd_approve_result(landing_case):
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
    ports.proc.programs["git"] = lambda call: (0, Result(0, b":100644 100644 a b M\0README.md\0"))
    path = team.root / "results/a.jsonl"
    ports.files.ensure_folder(path.parent)
    ports.files.write_text(path, '{"name":"earlier"}\n')
    cmd_approve(ports, team, SimpleNamespace(change=commit, commit=commit))
    assert [json.loads(line) for line in ports.files.read_text(path).splitlines()] == [
        {"name": "earlier"},
        {"name": "approval", "outcome": "pass", "revision": commit, "scope": "a", "at": "1970-01-01T00:01:40Z",
         "actor": "kong", "evidence": [f"land/approvals/{commit}.json"]},
    ]


def test_approve_docs_seat_result(landing_case):
    ports, team = landing_case
    approve_docs_seat(ports, team, "docs:follow", SimpleNamespace(commit_id="C", change_id="change"))
    path = team.root / "results/docs:follow.jsonl"
    assert [json.loads(line) for line in ports.files.read_text(path).splitlines()] == [
        {"name": "approval", "outcome": "pass", "revision": "C", "scope": "docs:follow",
         "at": "1970-01-01T00:01:40Z", "actor": "codeteam-land", "evidence": ["land/approvals/C.json"]},
    ]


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
    cmd_send_back(ports, team, SimpleNamespace(change=commit, commit=commit, finding=[("a/file:1", "1", "wrong")]))
    path = team.root / "results/a.jsonl"
    assert [json.loads(line) for line in ports.files.read_text(path).splitlines()] == [
        {"name": "approval", "outcome": "fail", "revision": commit, "scope": "a", "at": "1970-01-01T00:01:40Z",
         "actor": "kong", "evidence": [f"land/sent-back/{change}.json"]},
    ]

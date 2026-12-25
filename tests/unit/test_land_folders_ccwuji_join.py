# codechi:test zit
import json
import os
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.team import RequestTeam
from dan.landing.checks.record import record_tool_check
from dan.landing.folders import join as joining
from dan.landing.folders import join_save
from dan.model.errors import JjError
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize(
    "zone,members,partners,changed,expected_exit,expected_locks,expected_with",
    [
        ("app", None, [], None, None, ["zone/app"], ()),
        ("app", None, [], "paused", 2, ["zone/app"], ()),
        ("web", ["web", "app", "db"], ["app/wo2", "db"], None, None,
         ["zone/app", "zone/db", "zone/web"], ("app/rwt-wo2", "db")),
        ("web", ["web", "app"], [], "members", 3, ["zone/app", "zone/web"], None),
        ("app", ["app", "web"], ["web"], "ended", 3, ["zone/app", "zone/web"], None),
        ("app", ["app", "web"], ["web"], "renamed", 3, ["zone/app", "zone/web"], None),
    ],
    ids=["no-set-no-partners", "paused-join", "member-and-partner-order", "set-changed-mid-join",
         "set-ended-mid-join", "set-renamed-mid-join"],
)
def test_join_lock_order(tmp_path, monkeypatch, zone, members, partners, changed,
                         expected_exit, expected_locks, expected_with):
    ports = folder_case(now=lambda: "now")
    team = RequestTeam(ports, tmp_path)
    team.m["land"] = {"enabled": True}
    team.save_wo({"wo": "wo1", "zone": zone, "tree": str(tmp_path / "tree"),
                  "workspace": "wo1", "bookmark": f"zone/{zone}", "partners": partners})
    sets_file = team.dir / "sets.json"

    def write_set(zones, name="set1"):
        ports.files.write(sets_file, json.dumps({name: {"members": [
            {"zone": member, "wo": "wo1"} for member in zones
        ]}}))

    if members is not None:
        write_set(members)

    events = []
    held = []
    held_at_join = []

    @contextmanager
    def change_lock(bundle, owner, zone):
        assert (bundle, owner) == (ports, team)
        key = f"zone/{zone}"
        events.append(("enter", key))
        held.append(key)
        if len(events) == 1:
            if changed == "members":
                write_set(["web", "app", "db"])
            elif changed == "ended":
                ports.files.write(sets_file, json.dumps({}))
            elif changed == "renamed":
                write_set(members, "set2")
        try:
            yield
        finally:
            events.append(("exit", key))
            held.remove(key)

    def join(*args, **kwargs):
        held_at_join.append(set(held))
        return SimpleNamespace(status="joined", conflicts={}, warning=None)

    join_mock = Mock(side_effect=join)
    if changed == "paused":
        error = JjError("refused")
        error.answer = {"verb": "join", "ok": False, "outcome": "zone-paused", "exit": 3,
                        "lines": ["zone b is paused in /x/zwt/b: after-publish left its replay onto origin conflicted",
                                  "nothing was squashed and no ref moved"],
                        "owner": "the zone's coordinator", "paused_folder": "/x/zwt/b"}
        join_mock.side_effect = error
    monkeypatch.setattr(joining, "change_lock", change_lock)
    ports.history.join = join_mock
    ports.request_partners = lambda team, zone, wo: team.wo(wo)["partners"]
    ports.zone_set = lambda *_: next((dict(value, name=name) for name, value in
                                     json.loads(ports.files.read_text(sets_file)).items()), None) if members else None
    ports.set_partners = lambda team, zone, members, words, joining: words
    ports.git = Mock(return_value=SimpleNamespace(stdout="boundary\n"))
    ports.join_base = lambda base: {}
    ports.wuji_base = lambda tree: None
    ports.wuji_partner = lambda word: word.replace("/", "/rwt-")
    ports.not_joined = Mock(return_value=False)
    monkeypatch.setattr(joining, "require_tool_check", Mock(return_value={"tree": "tree", "own_diff": "a" * 64,
                                                                         "exit": 0}))
    if changed == "paused":
        ports.exit_on_paused = Mock(side_effect=SystemExit(ports.CONFLICT))

    exit_code = None
    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo="wo1"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == expected_exit
    assert [key for event, key in events if event == "enter"] == expected_locks
    if changed == "paused":
        ports.exit_on_paused.assert_called_once_with("join wo1", error)
        return
    if expected_with is None:
        join_mock.assert_not_called()
    else:
        join_mock.assert_called_once()
        assert held_at_join == [set(expected_locks)]
        assert "with_" in join_mock.call_args.kwargs
        assert tuple(join_mock.call_args.kwargs["with_"]) == expected_with


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, joining, 'git')
    isolate(monkeypatch, join_save, 'now')


@pytest.mark.parametrize("joined,boundary,own,past,expected", [
    (False, "base", "tip", "", "tip"),
    (True, None, "other", "", "tip"),
    (True, "base", "", "", "tip"),
    (True, "base", "mine tip", "mine", "base"),
    (True, "base", "mine", "", "base"),
    (True, "base", "mine", "mine", "tip"),
])
def test_rejoin_excludes_partner_history(joined, boundary, own, past, expected):
    rec = dict(tree="tree", base=boundary, merge_parents=["original", "web", "db"])
    if joined:
        rec["joined"] = "earlier"

    def history(tree, *args):
        assert tree == "tree"
        assert args[:6] == ("rev-list", "HEAD", "--not", "base", "web", "db")
        assert args[6:] in ((), ("tip",))
        return SimpleNamespace(stdout=past if args[6:] else own)

    ports = folder_case(git=Mock(side_effect=history))
    assert joining.zone_boundary(ports, rec, "tip") == expected
    assert ports.git.called == bool(joined and boundary)


@pytest.mark.parametrize("diff", ["original", "changed", None])
def test_carry_requires_same_own_diff(tmp_path, monkeypatch, diff):
    from dan.landing.folders import checks

    ports = folder_case(now=lambda: "moved")
    team = RequestTeam(ports, tmp_path)
    rec = dict(wo="w", tree=str(tmp_path), paths=["app"])
    row = dict(tree="old", own_diff="original", exit=0)
    digest = Mock(return_value=diff, side_effect=RuntimeError("unreadable") if diff is None else None)
    monkeypatch.setattr(checks, "tool_check_base", Mock(return_value="new-base"))
    monkeypatch.setattr(checks, "own_diff_hash", digest)
    monkeypatch.setattr(checks, "git_stdout", Mock(side_effect=["new-tree", "new-head"]))
    monkeypatch.setattr(checks, "now", lambda ports: ports.now())
    append = Mock()
    monkeypatch.setattr(checks, "append_tool_check", append)
    assert checks.carry_tool_check(ports, team, rec, row) is (diff == "original")
    digest.assert_called_once_with(ports, team, tmp_path, "new-base", ["app"])
    if diff == "original":
        append.assert_called_once_with(ports, team, "w", dict(row, tree="new-tree", commit="new-head",
                                                             time="moved", carried_from="old"))
    else:
        append.assert_not_called()


@pytest.mark.parametrize("zone_moved,partner_tip,path,conflicts,stands", [
    (False, "new", "web/file", {}, True),
    (True, "new", "web/file", {}, False),
    (False, "old", "", {}, False),
    (False, "new", "app/file", {}, False),
    (False, "new", "shared/file", {}, False),
    (False, "new", "web/file", {"merge": ["shared/file"]}, False),
])
def test_partner_move_preserves_pass_only_outside_zone(monkeypatch, zone_moved, partner_tip, path, conflicts, stands):
    from dan.landing.folders import rebase

    ports = folder_case(git=Mock(return_value=SimpleNamespace(stdout=path)))
    isolate(monkeypatch, rebase, "git")
    team = SimpleNamespace(zones={"app": ["app", "shared"]})
    partner = dict(zone="web", request="other", tip="old")
    before = dict(zone_moved=zone_moved, partners=[partner])
    ports.history.wuji.status = Mock(return_value=dict(partners=[dict(partner, tip=partner_tip)]))
    result = SimpleNamespace(status="moved", conflicts=conflicts)
    assert rebase.pass_stands(ports, team, dict(tree="tree", zone="app"), before, result) is stands
    if not zone_moved and not conflicts and partner_tip != "old":
        ports.git.assert_called_once_with("tree", "diff", "--name-only", "old", "new")
    else:
        ports.git.assert_not_called()


@pytest.mark.parametrize("scenario", ["on-tip", "old-base", "old-base-conflict", "finding-first", "finding-rejoin"])
def test_join_rebases_before_proof_and_carries_own_diff(tmp_path, monkeypatch, scenario):
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.fail("This test needs the real ccwuji on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("PATH", os.environ["PATH"])
    monkeypatch.delenv("MAKEFILES", raising=False)
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "user.email", "test@example.invalid")
    (repo / "app").mkdir()
    (repo / "app/own.txt").write_text("before\n")
    (repo / "app/zone.txt").write_text("before\n")
    git(repo, "add", "app")
    git(repo, "commit", "-m", "base")
    old = git(repo, "rev-parse", "HEAD")
    remote = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", str(remote))
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "origin", "main")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\njin = 2\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[2] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    ports.jin = FakeJin(ports.clock, {"own": Check((), lambda _: True)})
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", {"app": ["app"]})
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    request = tmp_path / "wo/app/rwt-R"
    ports.history.wuji.request_folder(repo, "app", "rwt-R", request, ("app",))
    (request / "app/own.txt").write_text("request change\n")
    ports.history.wuji.save(request, ("app/own.txt",), "request change")
    rec = {"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
           "tree": str(request), "zone_boundary": old, "paths": ["app"]}
    if scenario.startswith("finding-"):
        findings = [{"kind": "security", "where": "app/one.py:1", "text": "first", "severity": "high"}]
        if scenario == "finding-rejoin":
            findings.append({"kind": "security", "where": "app/two.py:2", "text": "second", "severity": "high"})
            rec.update(joined="earlier", findings_held=[["app/one.py:1", "first"]])
            held = team.dir / "security-held/app.jsonl"
            held.parent.mkdir(parents=True, exist_ok=True)
            held.write_text(json.dumps(findings[0]) + "\n")
        guard = Path(git(request, "rev-parse", "--absolute-git-dir")) / "codeteam-test-guards.json"
        guard.write_text(json.dumps({"reviews": [{"findings": findings}]}))
        ports.proc.spawn_detached = Mock()
    team.save_wo(rec)
    record_tool_check(ports, team, request, "R", [], 0)
    checks = team.dir / "checks/R.jsonl"
    original = json.loads(checks.read_text().splitlines()[0])
    tip = old
    if scenario in ("old-base", "old-base-conflict"):
        changed = "app/own.txt" if scenario == "old-base-conflict" else "app/zone.txt"
        (repo / changed).write_text("zone change\n")
        git(repo, "add", changed)
        git(repo, "commit", "-m", "zone change")
        tip = git(repo, "rev-parse", "HEAD")
        git(repo, "update-ref", "refs/heads/zone/app", tip, old)

    exit_code = None
    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo="R"))
    except SystemExit as error:
        exit_code = error.code

    assert exit_code == (2 if scenario == "old-base-conflict" else None)
    saved = team.wo("R")
    if scenario in ("finding-first", "finding-rejoin"):
        if scenario == "finding-first":
            assert saved["findings_held"] == [["app/one.py:1", "first"]]
            rows = [json.loads(line) for line in (team.dir / "security-held/app.jsonl").read_text().splitlines()]
            assert [(row["where"], row["text"]) for row in rows] == [("app/one.py:1", "first")]
            expected_notice = "app/one.py:1: first"
        else:
            assert saved["findings_held"] == [["app/one.py:1", "first"], ["app/two.py:2", "second"]]
            rows = [json.loads(line) for line in (team.dir / "security-held/app.jsonl").read_text().splitlines()]
            assert [(row["where"], row["text"]) for row in rows] == [
                ("app/one.py:1", "first"), ("app/two.py:2", "second")]
            expected_notice = "app/two.py:2: second"
        assert ports.proc.spawn_detached.call_count == 1
        notice = ports.proc.spawn_detached.call_args.args[0][2]
        assert " NOTE Orchestrator " in notice and expected_notice in notice
    assert saved["zone_boundary"] == (old if scenario == "old-base-conflict" else tip)
    assert saved.get("rebases", 0) == (1 if scenario in ("old-base", "old-base-conflict") else 0)
    joined = git(repo, "rev-parse", "zone/app")
    if scenario == "old-base-conflict":
        assert joined == tip
        assert not ports.jin.calls
        return
    assert git(repo, "rev-parse", joined + "^") == tip
    assert git(repo, "show", joined + ":app/own.txt") == "request change"
    assert [call[3] for call in ports.jin.calls] == [tip]
    rows = [json.loads(line) for line in checks.read_text().splitlines()]
    if scenario == "old-base":
        assert len(rows) == 2
        assert rows[1]["own_diff"] == original["own_diff"]
        assert rows[1]["carried_from"] == original["tree"]
        assert rows[1]["tree"] == git(repo, "rev-parse", joined + "^{tree}")
    assert not list((team.dir / "findings").glob("*.json*"))

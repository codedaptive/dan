# codechi:test zit
import json
import os
import pwd
import shutil
import subprocess
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.ccjin import Check, FakeJin
from dan.fakes.team import RequestTeam
from dan.landing.checks.command import tool_check
from dan.landing.checks.record import record_tool_check
from dan.landing.checks.set_check import tool_check_set
from dan.landing.checks.proof import gate, request_gate
from dan.landing.folders import cleanup, partners
from dan.landing.folders import join as joining
from dan.model.errors import JjError, WujiRefused
from dan.model.history import JoinResult
from dan.model.process import Result
from dan.paths.env_prefix import env_prefix
from dan.program.landing import open_landing
from dan.program.wujiflow import workflow
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate
from real_requests import real_join_case
from test_landing_sets_held import make_held_set_case, standin_ting


@pytest.mark.parametrize(
    "cat_result,tokens",
    [
        pytest.param(Result(1, b"", b"fatal: cat-file failed\n"), ("fatal: cat-file failed",), id="stderr"),
        pytest.param(Result(1, b"", b""), ("exit 1", "stdout: (empty)"), id="exit-without-output"),
        pytest.param(Result(-9, b"b" * 40 + b" commit\n", b""), ("SIGKILL", "-9", "b" * 40 + " commit"),
                     id="signal-with-output"),
    ],
)
def test_squash_sources_failure_names_result(tmp_path, capsys, cat_result, tokens):
    ports = folder_case()
    tip = "a" * 40

    def git(call):
        if call.argv[1] == "log":
            return 0, Result(0, f"{tip}\n".encode())
        return 0, cat_result

    ports.proc.programs["git"] = git
    with pytest.raises(SystemExit) as stopped:
        partners._squash_sources(ports, RequestTeam(ports, tmp_path), tmp_path, "refs/heads/zone/app")

    assert stopped.value.code == 1
    message = capsys.readouterr().err
    assert all(token in message for token in tokens)


@pytest.mark.parametrize(
    "zone,members,partners,changed,expected_exit,expected_locks,expected_with",
    [
        ("app", None, [], None, None, ["zone/app"], ()),
        pytest.param("app", None, ["core@05357c1c570263883043d3835f11203238f3fac1"], None, None,
                     ["zone/app", "zone/core"], ("core",), id="pinned-partner-bare-zone"),
        pytest.param("app", None, ["core@05357c1c570263883043d3835f11203238f3fac1"], "twice-moved", 3,
                     ["zone/app", "zone/core"], ("core",), id="pinned-partner-two-rebases"),
        ("app", None, [], "paused", 2, ["zone/app"], ()),
        ("web", ["web", "app", "db"], ["app/wo2", "db"], None, None,
         ["zone/app", "zone/db", "zone/web"], ("app/rwt-wo2", "db")),
        ("web", ["web", "app"], [], "members", 3, ["zone/app", "zone/web"], None),
        ("app", ["app", "web"], ["web"], "ended", 3, ["zone/app", "zone/web"], None),
        ("app", ["app", "web"], ["web"], "renamed", 3, ["zone/app", "zone/web"], None),
    ],
    ids=["no-set-no-partners", None, None, "paused-join", "member-and-partner-order", "set-changed-mid-join",
         "set-ended-mid-join", "set-renamed-mid-join"],
)
def test_join_lock_order(tmp_path, monkeypatch, capsys, zone, members, partners, changed,
                         expected_exit, expected_locks, expected_with):
    ports = folder_case(now=lambda: "now")
    team = RequestTeam(ports, tmp_path)
    ports.git_history.init(str(team.repo))
    team.save_wo({"wo": "wo1", "zone": zone, "tree": str(tmp_path / "tree"),
                  "workspace": "wo1", "bookmark": f"zone/{zone}", "partners": partners})
    sets_file = team.dir / "sets.json"

    def write_set(zones, name="set1"):
        ports.files.write(sets_file, json.dumps({name: {"members": [
            {"zone": member, "wo": "wo1"} for member in zones
        ], "named": "2026-12-22T00:00:00+00:00", "g4": {}}}))

    if members is not None:
        write_set(members)

    events = []
    held = []
    held_at_join = []

    @contextmanager
    def zit_lock(repo, key):
        assert repo == team.repo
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
        return JoinResult("moved" if changed == "twice-moved" else "joined", {}, None)

    join_mock = Mock(side_effect=join)
    if changed == "paused":
        error = JjError("refused")
        error.answer = {"verb": "join", "ok": False, "outcome": "zone-paused", "exit": 3,
                        "lines": ["zone b is paused in /x/zwt/b: after-publish left its replay onto origin conflicted",
                                  "nothing was squashed and no ref moved"],
                        "owner": "the zone's coordinator", "paused_folder": "/x/zwt/b"}
        join_mock.side_effect = error
    ports.history.zit_lock = zit_lock
    ports.history.join = join_mock
    ports.request_partners = lambda team, zone, wo: team.wo(wo)["partners"]
    ports.zone_set = lambda *_: next((dict(value, name=name) for name, value in
                                     json.loads(ports.files.read_text(sets_file)).items()), None) if members else None
    ports.set_partners = lambda team, zone, members, words, joining: words
    ports.git = Mock(return_value=SimpleNamespace(stdout="boundary\n"))
    ports.proc.programs["git"] = lambda call: (0, Result(0))
    ports.join_base = lambda base: {}
    ports.wuji_base = lambda tree: None
    ports.wuji_partner = lambda word: word.replace("/", "/rwt-")
    ports.not_joined = Mock(return_value=False)
    monkeypatch.setattr(joining, "require_tool_check", Mock(return_value={"tree": "tree", "own_diff": "a" * 64,
                                                                         "exit": 0}))
    monkeypatch.setattr(cleanup, "remove_request_tree", Mock())
    monkeypatch.setattr(joining, "stale_chain", Mock(return_value=""))
    if changed == "paused":
        ports.exit_on_paused = Mock(side_effect=SystemExit(ports.CONFLICT))

    passes = 2 if changed == "twice-moved" else 1
    for _ in range(passes):
        exit_code = None
        try:
            joining.cmd_join(ports, team, SimpleNamespace(wo="wo1"))
        except SystemExit as exc:
            exit_code = exc.code
        assert exit_code == expected_exit
        if changed == "twice-moved":
            assert any(line.startswith("moved wo1: rebased onto zone/app") for line in capsys.readouterr().out.splitlines())
    if changed == "twice-moved":
        rec = team.wo("wo1")
        assert rec["partners"] == ["core@05357c1c570263883043d3835f11203238f3fac1"]
        assert rec["rebases"] == 2
    if changed == "paused":
        ports.exit_on_paused.assert_called_once_with("join wo1", error)
        return
    assert [key for event, key in events if event == "enter"] == expected_locks * passes
    if expected_with is None:
        join_mock.assert_not_called()
    else:
        assert join_mock.call_count == passes
        assert held_at_join == [set(expected_locks)] * passes
        assert all(tuple(call.kwargs["with_"]) == expected_with for call in join_mock.call_args_list)


@pytest.mark.parametrize("status,warning,tokens", [
    ("joined", "sync warning", ("zone/app stayed at boundary, which does not contain tip tip",
                                "ccwuji status joined, conflicts {}", "warning sync warning")),
    ("joined", None, ("zone/app stayed at boundary, which does not contain tip tip",
                      "ccwuji status joined, conflicts {};")),
    ("not-joined", None, ("not-joined", "conflicts", "{}", "ccwuji answered not-joined")),
])
def test_join_names_reason(tmp_path, monkeypatch, capsys, status, warning, tokens):
    ports = folder_case(now=lambda: "now")
    team = RequestTeam(ports, tmp_path)
    ports.git_history.init(str(team.repo))
    team.save_wo({"wo": "wo1", "zone": "app", "tree": str(tmp_path / "tree"),
                  "workspace": "wo1", "bookmark": "zone/app", "partners": []})
    ports.history.zit_lock = lambda *_: nullcontext()
    ports.history.join = Mock(return_value=JoinResult(status, {}, warning))
    ports.request_partners = lambda *_: []
    ports.zone_set = lambda *_: None
    ports.git = lambda tree, *args, **kwargs: SimpleNamespace(stdout="tip\n" if args[-1] == "HEAD" else "boundary\n")
    ports.proc.programs["git"] = lambda call: (0, Result(1) if "merge-base" in call.argv else Result(0, b"boundary\n"))
    ports.join_base = lambda base: {}
    ports.not_joined = lambda *args: partners.not_joined(ports, *args)
    monkeypatch.setattr(joining, "require_tool_check", Mock(return_value={}))
    with pytest.raises(SystemExit) as stop:
        joining.cmd_join(ports, team, SimpleNamespace(wo="wo1"))
    assert stop.value.code == 1
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("not-joined wo1:"))
    assert all(token in line[len("not-joined wo1:"):] for token in tokens)


@pytest.mark.parametrize("words,rows,expected", [
    pytest.param(
        ["web/W"],
        [{"zone": "web", "request": "rwt-W", "tip": "d4b7b724" + "a" * 32}],
        "joined wo1: zone/app with web/W d4b7b724",
        id="request-partner",
    ),
    pytest.param(
        ["web/W", "db"],
        [{"zone": "web", "request": "rwt-W", "tip": "d4b7b724" + "a" * 32},
         {"zone": "db", "tip": "12345678" + "b" * 32}],
        "joined wo1: zone/app with web/W d4b7b724, db 12345678",
        id="request-and-zone-partners",
    ),
])
def test_join_names_partners(tmp_path, monkeypatch, capsys, words, rows, expected):
    ports = folder_case(now=lambda: "now")
    team = RequestTeam(ports, tmp_path)
    ports.git_history.init(str(team.repo))
    ports.files.ensure_folder(tmp_path / "tree")
    team.save_wo({"wo": "wo1", "zone": "app", "tree": str(tmp_path / "tree"),
                  "workspace": "wo1", "bookmark": "zone/app", "partners": words})
    ports.history.zit_lock = lambda *_: nullcontext()
    ports.history.join = Mock(return_value=JoinResult("joined", {}, None))
    ports.history.codeteam_ccwuji = Mock(return_value={"partners": rows})
    ports.history.wuji.status = Mock(return_value={"partners": rows})
    ports.request_partners = lambda *_: words
    ports.zone_set = lambda *_: None
    ports.git = lambda tree, *args, **kwargs: SimpleNamespace(stdout="boundary\n")
    ports.proc.programs["git"] = lambda call: (0, Result(0, b"" if "status" in call.argv else b"boundary\n"))
    ports.join_base = lambda base: {}
    ports.wuji_base = lambda tree: None
    ports.wuji_partner = partners.wuji_partner
    ports.not_joined = lambda *args: partners.not_joined(ports, *args)
    monkeypatch.setattr(joining, "require_tool_check", Mock(return_value={}))

    assert joining.cmd_join(ports, team, SimpleNamespace(wo="wo1")) in (None, 0)
    assert expected in capsys.readouterr().out.splitlines()


@pytest.mark.parametrize("exit_code,refusal,findings,remaining,cause", [
    (3, "inventory missing", [], 0, "Jin refused: inventory missing"),
    (2, None, ["index stale"], 4, "Jin exit 2, 4 remaining: index stale"),
])
def test_request_gate_names_reason(capsys, exit_code, refusal, findings, remaining, cause):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    ports.proc.programs["tmutil"] = lambda call: (0, Result(0))
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2}}
    ports.jin = FakeJin(ports.clock, {})
    ports.jin.prove = Mock(return_value={"exit": exit_code, "refusal": refusal, "findings": findings,
                                        "remaining": remaining, "tests": [], "feedback": []})
    with pytest.raises(SystemExit) as stop:
        request_gate(ports, team, {"tree": "/request", "wo": "R"}, "zone-sha")
    assert stop.value.code == (3 if exit_code == 3 else 1)
    line = next(line for line in capsys.readouterr().err.splitlines() if "Jin did not prove the request" in line)
    assert f"(level zut, --base zone-sha, Jin exit {exit_code}): {cause}" in line


def test_gate_reports_failure_message_and_findings(capsys):
    ports = folder_case(here=Path("/bin"), find_tool=lambda name: (name, []), output=print)
    ports.proc.programs["tmutil"] = lambda call: (0, Result(0))
    team = RequestTeam(ports)
    team.lab = False
    team.m = {"land": {"jin": 2}}
    ports.jin = FakeJin(ports.clock, {})
    ports.jin.prove = Mock(return_value={"exit": 1, "refusal": None, "remaining": 0, "feedback": [],
        "tests": [{"test": "t1", "result_id": None, "outcome": "fail", "seconds": None,
                   "answered": False, "disputed": False, "message": "assert 1 == 2"}],
        "findings": ["src/x.py, which git does not track"]})
    gate(ports, team, Path("/request"), level="zut", base="zone-sha")
    stderr = capsys.readouterr().err
    assert any("t1" in line and "assert 1 == 2" in line for line in stderr.splitlines())
    assert "src/x.py, which git does not track" in stderr


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, joining, 'git', 'now')


@pytest.mark.parametrize("scenario", ["vanished-sibling"], ids=["vanished-sibling"])
def test_join_sibling_status_refusal(tmp_path, monkeypatch, capsys, scenario):
    ports, team, _, _, app, _, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin")
    temporary_folder = ports.files.temporary_folder
    monkeypatch.setattr(ports.files, "temporary_folder",
                        lambda *, parent=None, prefix=None: temporary_folder(parent=tmp_path, prefix=prefix))
    assert tool_check_set(ports, team, "pair") == 0
    team.m["land"]["jin"] = 2
    ports.jin = FakeJin(ports.clock, {"own": Check((), lambda _: True)})
    base = ports.history.wuji.status(app)["base"]
    real_ccwuji = ports.history.codeteam_ccwuji
    status_calls = []
    sleeps = []
    monkeypatch.setattr(ports.clock, "sleep", sleeps.append)

    def ccwuji(args, *a, **kw):
        if args == ["status"]:
            status_calls.append(1)
            if len(status_calls) == 5:
                raise WujiRefused({"verb": "status", "ok": False, "outcome": "failed", "exit": 5,
                                   "next": "repeat the same command",
                                   "lines": [f"git: no exit code: no folder at {tmp_path / 'other' / 'tree'}"]})
            answer = real_ccwuji(args, *a, **kw)
            return {**answer, "base": base}
        return real_ccwuji(args, *a, **kw)

    monkeypatch.setattr(ports.history, "codeteam_ccwuji", ccwuji)
    with pytest.raises(SystemExit) as stopped:
        joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
    assert stopped.value.code == 3
    output = capsys.readouterr()
    assert "join APP:" in output.out
    assert "ccwuji status" in output.out
    assert "no folder at" in output.err
    assert sleeps == []


def test_join_refuses_pin_saved_during_proof(tmp_path, monkeypatch, capsys):
    ports, team, git, _, _, web, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin")
    standin_ting(tmp_path, ports)
    assert tool_check_set(ports, team, "pair") == 0
    old_pin = git(web, "rev-parse", "HEAD")
    team.m["land"]["jin"] = 2

    def save_partner(_):
        (web / "web/file").write_text("saved during join\n")
        ports.history.wuji.save(web, ("web/file",), "move web pin")
        return True

    ports.jin = FakeJin(ports.clock, {"own": Check((), save_partner)})
    capsys.readouterr()
    with pytest.raises(SystemExit) as stopped:
        joining.cmd_join(ports, team, SimpleNamespace(wo=wo))
    assert git(web, "rev-parse", "HEAD") != old_pin
    assert stopped.value.code == 3
    assert any("pin" in line.lower() and "web" in line.lower()
               for line in capsys.readouterr().out.splitlines())


def test_partner_base_ignores_vanished_folder(tmp_path, monkeypatch):
    if not shutil.which("ccwuji"):
        pytest.skip("ccwuji is not on PATH")
    ports, team, _, repo, app, _, _, marker = make_held_set_case(
        tmp_path, monkeypatch, "on_full_merge", Path(__file__).resolve().parents[3] / "bin")
    gone = tmp_path / "wo/app/rwt-GONE"
    ports.history.wuji.request_folder(repo, "app", "rwt-GONE", gone, ("app",))
    shutil.rmtree(gone)

    assert tool_check(ports, team, app, "APP", []) == 0
    assert marker.exists()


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
    ports.git_history = SimpleNamespace(merge_bases=Mock(return_value=["old-base"]), changed_paths=Mock(return_value=[]))
    team = RequestTeam(ports, tmp_path)
    rec = dict(wo="w", tree=str(tmp_path), paths=["app"])
    row = dict(tree="old", commit="old-head", own_diff="original", exit=0, mode="own-tree: base did not build")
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
        append.assert_called_once_with(ports, team, "w", dict(row, tree="new-tree", folder=str(tmp_path),
                                                             commit="new-head", time="moved", carried_from="old"))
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


def _join_rebase_setup(tmp_path, monkeypatch, recorded=True, jin=2, checked=True):
    binary = shutil.which("ccwuji")
    if binary is None:
        pytest.skip("ccwuji is not on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("PATH", os.environ["PATH"])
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
                        f'[land]\nenabled = true\nv55 = true\njin = {jin}\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    ports.jin = FakeJin(ports.clock, {"own": Check((), lambda _: True)}, recorded=recorded)
    team = ports.team(manifest)
    ports.history.wuji.initialize(repo, "main", "integration", {"app": ["app"]})
    ports.history.wuji.zone_folder(repo, "app", tmp_path / "zwt/app")
    request = tmp_path / "wo/app/rwt-R"
    ports.history.wuji.request_folder(repo, "app", "rwt-R", request, ("app",))
    (request / "app/own.txt").write_text("request change\n")
    ports.history.wuji.save(request, ("app/own.txt",), "request change")
    team.save_wo({"wo": "R", "zone": "app", "workspace": "rwt-R", "bookmark": "zone/app",
                  "tree": str(request), "zone_boundary": old, "paths": ["app"]})
    checks = team.dir / "checks/R.jsonl"
    original = None
    if checked:
        record_tool_check(ports, team, request, "R", [], 0)
        original = json.loads(checks.read_text().splitlines()[0])
    (repo / "app/zone.txt").write_text("zone change\n")
    git(repo, "add", "app/zone.txt")
    git(repo, "commit", "-m", "zone change")
    tip = git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/heads/zone/app", tip, old)
    return git, repo, request, ports, team, checks, original, tip


def test_join_without_set_does_not_wait_for_set_lock(tmp_path, monkeypatch):
    git, repo, _, ports, team, _, _, tip = _join_rebase_setup(tmp_path, monkeypatch)
    standin_ting(tmp_path, ports)
    with ports.file_lock(team.dir / "v55-set-unrelated.lock"):
        joining.cmd_join(ports, team, SimpleNamespace(wo="R"))
        assert git(repo, "rev-parse", "zone/app") != tip


def test_join_rebases_before_proof_and_carries_own_diff(tmp_path, monkeypatch):
    git, repo, request, ports, team, checks, original, tip = _join_rebase_setup(tmp_path, monkeypatch)
    standin_ting(tmp_path, ports)

    joining.cmd_join(ports, team, SimpleNamespace(wo="R"))

    joined = git(repo, "rev-parse", "zone/app")
    assert git(repo, "rev-parse", joined + "^") == tip
    assert git(repo, "show", joined + ":app/own.txt") == "request change"
    assert [call[3] for call in ports.jin.calls] == [tip]
    rows = [json.loads(line) for line in checks.read_text().splitlines()]
    assert len(rows) == 2
    assert rows[1]["own_diff"] == original["own_diff"]
    assert rows[1]["carried_from"] == original["tree"]
    assert rows[1]["tree"] == git(repo, "rev-parse", joined + "^{tree}")
    assert not list((team.dir / "findings").glob("*.json*"))


def test_join_refused_after_rebase_keeps_carried_row(tmp_path, monkeypatch):
    git, repo, request, ports, team, checks, original, tip = _join_rebase_setup(tmp_path, monkeypatch, recorded=False)
    standin_ting(tmp_path, ports)

    with pytest.raises(SystemExit) as refusal:
        joining.cmd_join(ports, team, SimpleNamespace(wo="R"))
    assert refusal.value.code != 0
    rows = [json.loads(line) for line in checks.read_text().splitlines()]
    assert len(rows) == 2
    assert rows[1]["own_diff"] == original["own_diff"]
    assert rows[1]["carried_from"] == original["tree"]
    assert rows[1]["tree"] == git(request, "rev-parse", "HEAD^{tree}")
    assert git(repo, "rev-parse", "zone/app") == tip

    ports.jin.recorded = True
    joining.cmd_join(ports, team, SimpleNamespace(wo="R"))

    joined = git(repo, "rev-parse", "zone/app")
    assert git(repo, "rev-parse", joined + "^") == tip
    assert git(repo, "show", joined + ":app/own.txt") == "request change"
    assert len(checks.read_text().splitlines()) == 2


def test_join_no_jin_rebases_before_tool_check(tmp_path, monkeypatch, capsys):
    git, repo, request, ports, team, checks, _, tip = _join_rebase_setup(tmp_path, monkeypatch, jin=0, checked=False)

    with pytest.raises(SystemExit) as moved:
        joining.cmd_join(ports, team, SimpleNamespace(wo="R"))
    assert moved.value.code == 3
    assert "moved R: rebased onto zone/app; run tool-check and join again" in capsys.readouterr().out
    assert git(repo, "rev-parse", "zone/app") == tip
    assert git(request, "show", "HEAD:app/zone.txt") == "zone change"

    record_tool_check(ports, team, request, "R", [], 0)
    joining.cmd_join(ports, team, SimpleNamespace(wo="R"))

    joined = git(repo, "rev-parse", "zone/app")
    assert git(repo, "rev-parse", joined + "^") == tip
    assert git(repo, "show", joined + ":app/own.txt") == "request change"


@pytest.mark.parametrize("base_g,head,expected,mode", [
    ('let x: u32 = "s"; x', 'pub fn g() -> u32 { let v = 3; 2 }\n', 0, "own-tree: base did not build"),
    ('let x: u32 = "s"; x', 'pub fn g() -> u32 { 2 }\nfn unused() {}\n', 0, "own-tree: base did not build"),
    ('let x: u32 = "s"; x', '// note\npub fn g() -> u32 { 2 }\nfn unused() {}\n', 0, "compare"),
    ('2', '// note\npub fn g() -> u32 { 2 }\n', 0, "compare"),
    ('let x: u32 = "s"; x',
     'pub fn g() -> u32 { let x: u32 = "s"; x }\nfn unused() -> u32 { let z: u32 = "w"; z }\n',
     5, "compare"),
], ids=["broken-base-clean-request", "broken-base-adds-fault", "broken-base-adds-comment", "healthy-base-compare",
        "broken-head"])
def test_tool_check_own_tree(tmp_path, monkeypatch, base_g, head, expected, mode):
    binary = shutil.which("ccwuji")
    if not binary or not shutil.which("cctao") or not shutil.which("cargo"):
        pytest.skip("ccwuji, cctao and cargo must be on PATH")
    for key in tuple(os.environ):
        if key.startswith(("GIT_", "CODETEAM_", env_prefix())):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_AUTHOR_NAME", "Test")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "Test")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "test@example.invalid")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("RUSTUP_HOME", str(Path(pwd.getpwuid(os.getuid()).pw_dir) / ".rustup"))
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)

    git("init", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    (repo / "src").mkdir()
    (repo / "tao.toml").write_text('version = 1\nowner = "t"\nbaseline = ["standard@2"]\n\n[[rule]]\n'
                                   'id = "t-dead-code"\nengine = "clippy"\nkind = "quality"\ncheck = "dead_code"\n'
                                   'paths = ["**/*.rs"]\nseverity = "error"\nenforces = "No dead code."\n'
                                   'fix = "Delete it."\n')
    (repo / "Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\nedition = "2021"\n')
    (repo / ".gitignore").write_text('/target\n/Cargo.lock\n')
    (repo / "src/lib.rs").write_text(f'pub fn f() -> u32 {{ 1 }}\npub fn g() -> u32 {{ {base_g} }}\n')
    git("add", ".")
    git("commit", "-m", "base")
    remote = tmp_path / "origin.git"
    git("init", "--bare", str(remote))
    git("remote", "add", "origin", str(remote))
    git("push", "origin", "main")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\nbase = "main"\n'
                        '[land]\nenabled = true\nv55 = true\njin = 2\n'
                        '[[lanes]]\nname = "app"\npath = "src"\n')
    ports = open_landing(Path(__file__).resolve().parents[3] / "bin")
    ports.history = workflow(proc=ports.proc, files=ports.files, clock=ports.clock, binary=binary)
    team = ports.team(manifest)
    wuji = ports.history.wuji
    wuji.initialize(repo, "main", "integration", {"app": ["src"]})
    wuji.zone_folder(repo, "app", tmp_path / "zone-app")
    request = tmp_path / "wo/app/rwt-R"
    wuji.request_folder(repo, "app", "rwt-R", request, ("src",))
    source = request / "src/lib.rs"
    source.write_text('pub fn f() -> u32 { 1 }\n' + head)
    wuji.save(request, ("src/lib.rs",), "request")
    team.save_wo({"wo": "R", "zone": "app", "tree": str(request), "paths": ["src"]})

    code = tool_check(ports, team, request, "R", [str(source)])
    row = json.loads((team.dir / "checks/R.jsonl").read_text().splitlines()[-1])
    assert code == expected
    assert row["exit"] == expected
    assert row.get("mode") == mode

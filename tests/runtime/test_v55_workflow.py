# codechi:test zit
"""Session decisions previously exercised through a multi-team shell scenario."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.model.process import Result
from dan.runtime.doors import accept
from dan.runtime.doors.integration import read_picks
from dan.runtime.doors.ready import require_ready
from dan.runtime.team import Team
from dan.runtime.watch import Watch


@pytest.mark.parametrize("product,expected,title", [
    pytest.param("", "demo", "Demo", id="absent"),
    pytest.param('product = ""\n', "demo", "Demo", id="empty"),
    pytest.param("product = 5\n", "demo", "Demo", id="non-string"),
    pytest.param('product = "acme"\n', "acme", "Acme", id="string"),
])
def test_team_name_from_manifest(runtime_session, shared_files, tmp_path, product, expected, title):
    manifest = tmp_path / "demo.toml"
    shared_files.write_text(manifest, product + 'repo = "~/repo"\nbase = "main"\n')
    team = runtime_session.Team(manifest)
    assert (team.product, team.title) == (expected, title)


@pytest.mark.parametrize("case", ["valid", "bad", "empty"])
def test_picks_resolve_once_in_file_order(runtime_session, team, shared_files, case):
    picks = team.root / "picks"
    team.repo = team.root
    shared_files.write_text(picks, "# review\n" + ("" if case == "empty" else "a subject\nb # comment\nalias\n"))

    def git(req):
        assert req.argv[3:6] == ("rev-parse", "--verify", "-q")
        word = req.argv[6].removesuffix("^{commit}")
        return 0, Result(int(word == "b" and case == "bad"), b"first" if word in {"alias", "a"} else b"second")

    runtime_session.ports.proc.programs["git"] = git
    if case == "valid":
        assert read_picks(runtime_session.ports, team, picks) == ["first", "second"]
    else:
        with pytest.raises(SystemExit, match="not a commit" if case == "bad" else "names no commits"):
            read_picks(runtime_session.ports, team, picks)


@pytest.mark.parametrize("changed", ["", "tip", "features", "step"])
def test_ready_needs_all_deciders_for_the_same_change(runtime_session, team, shared_files, changed):
    team.general = team.root / "general.log"
    team.orc_name, team.builder, team.guard = lambda: "Orc", "Nagatha", "Kong"
    approval = "promote a,b @0123456789"
    other = {"tip": "promote a,b @0123456788", "features": "promote a @0123456789",
             "step": "integrate a,b @0123456789"}.get(changed, approval)
    shared_files.write_text(team.general, f"now | Orc | READY all | {approval}\nnow | Nagatha | READY Orc | {approval}\n"
                            f"now | Kong | READY Orc | {other}\nnow | Kong | NOTE Orc | {approval}\n")
    if changed:
        with pytest.raises(SystemExit, match="waiting for READY from Kong"):
            require_ready(runtime_session, team, "promote", ["b", "a"], "0123456789abc")
    else:
        require_ready(runtime_session, team, "promote", ["b", "a"], "0123456789abc")


@pytest.mark.parametrize("case", ["wrong-kind", "unmerged", "dirty", "landed"])
def test_remove_worktree_preserves_unaccepted_work(runtime_session, team, shared_files, monkeypatch, case):
    team.repo, team.prefix, team.origin_cleanup = team.root, "lane/", False
    tree = team.root / "lead"
    shared_files.ensure_folder(tree)
    shared_files.write_text(team.team_file, '{"lanes":{"a":{}}}')
    monkeypatch.setattr(accept, "lane_worktree", lambda *args: team.root / "lane")
    monkeypatch.setattr(accept, "_in_lane", lambda *args: case != "unmerged")
    monkeypatch.setattr(accept, "_worktree_of", lambda *args: tree)
    calls = []

    def git(req):
        calls.append(req.argv[3:])
        return 0, Result(0, b" M file" if case == "dirty" and req.argv[3] == "status" else b"")

    runtime_session.ports.proc.programs["git"] = git
    args = SimpleNamespace(lane="a", branch="main" if case == "wrong-kind" else "worktree-id")
    if case == "landed":
        accept.cmd_remove_worktree(runtime_session, team, args)
        assert calls[-3:] == [("worktree", "remove", "--force", str(tree)), ("worktree", "prune"),
                              ("branch", "-D", "worktree-id")]
    else:
        with pytest.raises(SystemExit, match={"wrong-kind": "only request", "dirty": "uncommitted changes",
                                               "unmerged": "it stays"}[case]):
            accept.cmd_remove_worktree(runtime_session, team, args)
        assert not any(row[0] in {"branch", "worktree"} for row in calls)


def test_feature_wait_notifies_once_and_preserves_other_waits(runtime_session, team, shared_files):
    team.target, team.lane_channel = "exchange", lambda name: team.root / name
    record = {"lanes": {"a": {}, "b": {}}}
    shared_files.write_text(team.team_file, json.dumps(record))
    for feature in ("two", "one", "two"):
        runtime_session.cmd_await(team, SimpleNamespace(lane="a", feature=feature))
    assert shared_files.read_text(team.ledger("a") / "awaits.txt") == "one\ntwo\n"
    runtime_session.post = Mock()
    for _ in range(2):
        runtime_session.tell_waiting_lanes(team, record, "one", "Coord-b")
    runtime_session.post.assert_called_once_with(
        team, team.root / "a", "Coord-b", "NOTE", "Coordinator-a", "feature one is on exchange: run pull-down")
    assert runtime_session.awaited(team, "a") == {"two"}


@pytest.mark.parametrize("name,expected", [
    ("a", {"a", "Coordinator-a"}), ("kong", {"kong", "Coordinator-kong"}), ("orc", {"orc", "Orchestrator"}),
], ids=["seat-display-a", "seat-display-kong", "seat-display-orc"])
def test_own_names(runtime_session, name, expected):
    team = Team.__new__(Team)
    team.m = {"product": "demo"}
    assert runtime_session.own_names(team, name) == expected


@pytest.mark.parametrize("name,seats,expected", [
    ("a", {}, "Coordinator-a"), ("kong", {}, "kong"),
    ("orc", {"orchestrator": "Conductor"}, "Conductor"),
], ids=["seat-display-lane", "seat-display-assistant", "seat-display-orchestrator"])
def test_tab_of(runtime_session, team, name, seats, expected):
    team.m = {"product": "demo", "seats": seats}
    assert runtime_session.tab_of(team, {"lanes": {"a": {}}}, name) == expected


@pytest.mark.parametrize("line,expected", [
    ("now | Orc | NOTE all | Coord-a", False), ("now | Coord-a | NOTE b | hi", False),
    ("now | Orc | NOTE b, Coord-a | hi", True), ("now | Orc | NOTE Coord-ab | hi", False),
    ("not a message", False),
])
def test_watch_matches_only_named_recipients(line, expected):
    assert Watch.addressed_to(line, {"a", "Coord-a"}) is expected


@pytest.mark.parametrize("case", ["absent", "broken", "invalid", "live"])
def test_tmux_tabs_distinguish_absence_from_failure(runtime_session, case):
    result = {"absent": Result(1, stderr=b"no server running"), "broken": Result(1, stderr=b"permission denied"),
              "invalid": Result(0, b"bad\tname"), "live": Result(0, b"group\t2\ta\t0\ngroup\t3\tb\t1\n")}[case]
    runtime_session.ports.proc.programs["tmux"] = lambda req: (0, result)
    if case in ("broken", "invalid"):
        with pytest.raises(RuntimeError, match="list-windows"):
            runtime_session.live_tabs()
    else:
        assert runtime_session.live_tabs() == ({"a": "=group:2"} if case == "live" else {})


@pytest.mark.parametrize("case", ["working", "no-pane", "stubborn", "gone"])
def test_swap_requires_a_done_lane_and_confirmed_exit(runtime_session, team, shared_files, case):
    shared_files.write_text(team.home / "registry.json", '{"a":{"pid":42,"launched_at":1}}')
    runtime_session.done_quiet_min = Mock(return_value=None if case == "working" else 20)
    runtime_session.type_checked = Mock(return_value=case != "no-pane")
    runtime_session._RT = SimpleNamespace(wait_gone=Mock(return_value=case == "gone"))
    runtime_session.put_to_sleep = Mock()
    assert runtime_session.swap_out(team, {}, "a", 100) == (case == "gone")
    assert runtime_session.put_to_sleep.called == (case == "gone")
    assert runtime_session.type_checked.call_count == {"working": 0, "no-pane": 1, "stubborn": 2, "gone": 1}[case]


def test_wait_unknown_lane(runtime_session, team, shared_files):
    shared_files.write_text(team.team_file, json.dumps({"lanes": {"a": {}}}))
    with pytest.raises(SystemExit, match="unknown lane 'zz'"):
        runtime_session.cmd_await(team, SimpleNamespace(lane="zz", feature="f"))
    assert not shared_files.exists(team.ledger("zz") / "awaits.txt")

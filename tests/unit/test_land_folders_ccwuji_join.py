import json
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.team import RequestTeam
from dan.landing.folders import cleanup, receipts
from dan.landing.folders import join as joining
from dan.model.errors import JjError
from dan.testing.landing_folders import folder_case
from dan.testing.landing_jobs import isolate


@pytest.mark.parametrize("root_files,status,paths", [
    ([], "", None),
    (["jin.toml"], " M validation/jin/modified.json\n?? validation/jin/new.json\n"
     " D validation/jin/deleted.json\n",
     ["validation/jin/modified.json", "validation/jin/new.json", "validation/jin/deleted.json"]),
    (["jin.toml"], " M validation/jin/modified.json\n M app/file\n", []),
    (["jin.toml"], " M app/file\n", []),
], ids=["no-ccjin", "receipt-changes", "receipts-and-other-work", "no-receipt-changes"])
def test_carry_receipts_ccwuji(tmp_path, monkeypatch, root_files, status, paths):
    git = Mock(return_value=SimpleNamespace(stdout=status))
    save = Mock()
    ports = folder_case(history_report=git)
    team = RequestTeam(ports, tmp_path)
    team.m = {"land": {"root_files": root_files}}
    ports.history.save_paths = save
    receipts.carry_receipts(ports, team, {"tree": str(tmp_path)})
    if paths is None:
        git.assert_not_called()
    else:
        git.assert_called_once_with(["status", "--porcelain", "-uall", "--no-renames"], tmp_path)
    if paths:
        save.assert_called_once_with(tmp_path, paths, "receipts")
    else:
        save.assert_not_called()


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
        return SimpleNamespace(status="joined", conflicts={}, warning=None)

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
    ports.join_base = lambda base: {}
    ports.wuji_base = lambda tree: None
    ports.wuji_partner = lambda word: word.replace("/", "/rwt-")
    ports.not_joined = Mock(return_value=False)
    monkeypatch.setattr(joining, "require_tool_check", Mock(return_value={"tree": "tree", "own_diff": "a" * 64,
                                                                         "exit": 0}))
    monkeypatch.setattr(cleanup, "remove_request_tree", Mock())
    if changed == "paused":
        ports.exit_on_paused = Mock(side_effect=SystemExit(ports.CONFLICT))

    exit_code = None
    try:
        joining.cmd_join(ports, team, SimpleNamespace(wo="wo1"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == expected_exit
    if changed == "paused":
        ports.exit_on_paused.assert_called_once_with("join wo1", error)
        return
    assert [key for event, key in events if event == "enter"] == expected_locks
    if expected_with is None:
        join_mock.assert_not_called()
    else:
        join_mock.assert_called_once()
        assert held_at_join == [set(expected_locks)]
        assert "with_" in join_mock.call_args.kwargs
        assert tuple(join_mock.call_args.kwargs["with_"]) == expected_with


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, joining, 'git', 'now')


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

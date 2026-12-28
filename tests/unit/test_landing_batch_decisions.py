# codechi:test rit
"""Admission, failure routing and recovery of single and grouped landings."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.checks import owners, owed
from dan.landing.folders import coordinators
from dan.landing.land_files import LANDING_FILE, MOVES_FILE, POSITIONS_FILE, SETS_FILE
from dan.landing.landing import (
    assemble,
    attribution,
    batch,
    blast,
    change,
    drain,
    failure,
    holds,
    integration,
    membership,
    placement,
)
from dan.landing.moves import records, report, retry
from dan.landing.publication import reset
from dan.model.errors import JjError
from dan.testing.check_marker import check_marker


@pytest.mark.parametrize("missing,expected", [(None, ["B", "C", "A"]), ("app", ["B"]), ("core", ["B"])])
def test_queue_set_at_last_approval(landing_case, missing, expected):
    ports, team = landing_case
    team.zones = {"app": [], "web": [], "core": []}
    changes = {"app": "A", "web": "B", "core": "C"}
    changes.pop(missing, None)
    ports.history.squash_out = lambda repo, cwd, base, zone: changes.get(zone.removeprefix("zone/"))
    ports.history.resolve_revision = lambda repo, change: (change, f"{change}-commit")
    ports.history_git = lambda args, cwd: SimpleNamespace(
        stdout="base\nWuji-Squash-Of: source\n" if "-1" in args else "Request: work\n"
    )
    ports.files.ensure_folder(team.dir / "approvals")
    times = {"app": "2026-01-01", "web": "2026-01-02", "core": "2026-01-03"}
    for zone, change_id in changes.items():
        commit = f"{change_id}-commit"
        team.save_record(team.dir / "approvals" / f"{commit}.json", {
            "zone": zone, "commit_id": commit, "approved": f"{times[zone]}T00:00:00+00:00"
        })
    team.save_record(team.dir / SETS_FILE, {
        "pair": {"members": [{"zone": "core", "wo": "work"}, {"zone": "app", "wo": "work"}]}
    })
    assert list(batch.batch_queue(ports, team)) == expected


@pytest.mark.parametrize("conflicted,code", [(True, 2), (False, 3)])
def test_empty_landing_exit(landing_case, monkeypatch, conflicted, code):
    ports, team = landing_case

    def land(p, t, ids, conflicts, zones):
        assert ids == ["A"] and zones == {"A": "app"}
        if conflicted:
            conflicts.extend(ids)
        return None, None

    monkeypatch.setattr(assemble, "land_batch", land)
    with pytest.raises(SystemExit) as exc:
        change._land_queue(ports, team, {"A": "app"})
    assert exc.value.code == code


def test_conflicting_batch_arguments(landing_case):
    ports, team = landing_case
    team.m["land"] = {"enabled": True}
    with pytest.raises(SystemExit) as exc:
        change.cmd_land_change(ports, team, SimpleNamespace(change="A", all=True))
    assert exc.value.code == 2


@pytest.mark.parametrize(
    "guard,cause",
    [
        ("no_build", "land-change: A is landed and waits for its verdict"),
        ("g7_started", "land-change: combined integration tests started at then (combined-tests-run pid {pid})"),
        (None, None),
    ],
)
def test_add_to_waiting_batch(landing_case, monkeypatch, capsys, guard, cause):
    ports, team = landing_case
    rec = {"change_id": "A"}
    monkeypatch.setattr(batch, "batch_queue", lambda p, t: {"A": "app", "B": "web"})
    add = Mock()
    monkeypatch.setattr(assemble, "_add", add)
    if guard:
        rec.update(check_marker(ports, "live") if guard == "g7_started" else {guard: True})
        with pytest.raises(SystemExit) as exc:
            assemble.add_to_landed(ports, team, "land-change", None, rec)
        assert exc.value.code == 5
        assert cause.format(pid=rec.get("g7_pid")) in capsys.readouterr().err
        add.assert_not_called()
    else:
        assemble.add_to_landed(ports, team, "land-change", None, rec)
        add.assert_called_once_with(ports, team, rec, {"B": "web"})


def test_progressive_record():
    first = {"change_id": "A", "position": "one", "changed": ["a"]}
    second = {"change_id": "B", "position": "two", "changed": ["b"]}
    single = assemble._record("base", [first], "then", ["a"], {})
    assert single == dict(first, base="base", time="then")
    pair = assemble._record("base", [first, second], "now", ["a", "b"], {})
    assert pair == dict(batch=[first, second], position="two", base="base", time="now", changed=["a", "b"])
    added = assemble._record("base", [first, second], "now", ["a", "b"], {"time": "then", "base": "base"})
    assert added == dict(pair, time="then", added="now")


@pytest.mark.parametrize(
    "error,unknown",
    [
        ("Needed a single revision", True),
        ("change A names 0 squashes at refs/wuji/squash/", True),
        ("bad config", False),
    ],
)
def test_unknown_revision(error, unknown):
    assert holds.unknown_revision(JjError(error)) is unknown


@pytest.mark.parametrize("zones,expected", [(["app"], ["app", "orc"]), (["orc", "web"], ["orc", "web"])])
def test_orc_once(landing_case, zones, expected):
    _, team = landing_case
    team.zones = dict.fromkeys(zones)
    assert coordinators.v55_zones(team) == expected


@pytest.mark.parametrize("lookup", ["commit", "change"])
def test_first_zone_and_no_match(landing_case, monkeypatch, lookup, capsys):
    ports, team = landing_case
    team.zones = {"app": [], "web": []}
    if lookup == "commit":
        find = integration.zone_at_commit
        monkeypatch.setattr(integration, "zone_squash_commit", lambda *args: "same")
        assert find(ports, team, "missing", None) is None
    else:
        find = coordinators.zone_for_squash
        monkeypatch.setattr(integration, "zone_squash", lambda *args: "same")
    assert find(ports, team, "same", "inspect") == "app"
    with pytest.raises(SystemExit) as exc:
        find(ports, team, "missing", "inspect")
    assert exc.value.code == 5 and "inspect:" in capsys.readouterr().err


def test_integration_folder(landing_case, monkeypatch):
    ports, team = landing_case
    ensure, seed, register = Mock(), Mock(), Mock()
    monkeypatch.setattr(integration, "ensure_ccwuji_repo", ensure)
    monkeypatch.setattr(integration, "seed_folder", seed)
    monkeypatch.setattr(integration, "index_folder_later", register)
    ports.exclude_build_dirs = Mock()
    ports.history.add_zone_folder = Mock(side_effect=lambda repo, path, *args: ports.files.ensure_folder(path))
    folder = integration.integration_folder(ports, team)
    assert integration.integration_folder(ports, team) == folder
    ports.exclude_build_dirs.assert_called_once_with(folder)
    assert ensure.call_count == seed.call_count == 2
    assert register.call_args_list == [((ports, folder),), ((ports, folder),)]
    assert all(call.kwargs == {"wait": False} for call in seed.call_args_list)


@pytest.mark.parametrize("complete", [False, True])
def test_blast_requires_complete_index(landing_case, complete):
    ports, team = landing_case
    ports.which = str
    ports.ting = "ccting"
    index = team.repo / ".codegraph"
    ports.files.ensure_folder(index)
    ports.files.write_text(index / blast.CCTING_DB, "")
    answer = {
        "completeness": {"complete": complete},
        "impacted": [{"path": "a.py", "span": "L3-L7", "name": "caller"}],
    }
    ports.run_tool = Mock(return_value=SimpleNamespace(stdout=json.dumps(answer)))
    label, result = blast.landing_blast(ports, team, team.repo, "base")
    if complete:
        assert (label, result) == ("ccting", (["    called by caller (a.py:3)"], ["a.py"]))
    else:
        assert "no usable answer" in label and result is None


def test_landing_list(landing_case, monkeypatch):
    ports, team = landing_case
    team.m["land"] = {"test_globs": ["tests/*"]}
    monkeypatch.setattr(membership, "out", lambda *a: "a.py\ntests/direct.py\n")
    monkeypatch.setattr(
        blast, "landing_blast", lambda *a: ("ccting", ([], ["a.py", "b.py", "b.py", "tests/indirect.py"]))
    )
    assert membership.landing_list(ports, team, team.repo, "base", "tip") == ["a.py", "tests/direct.py", "b.py"]


def test_folder_index_precedes_repository(landing_case):
    from dan.fakes.index_backup import MemoryBackup

    ports, team = landing_case
    ports.backup = MemoryBackup(ports.files)
    tree = team.root / "work"
    for root, name in ((team.repo, "outer"), (tree, "inner")):
        db = root / ".codegraph/codegraph.db"
        ports.files.ensure_folder(db.parent)
        ports.files.write_text(db, "")
        ports.backup.symbols[db] = {"a.py": [("method", name, 1, 12)]}
        assert attribution.function_ranges(ports, team, tree, "a.py", 5) == [(name, 1, 12)]


@pytest.mark.parametrize(
    "ranges,expected", [(None, ["A", "B"]), ({"a.py": [(4, 7)]}, ["B"]), ({"b.py": [(1, 4)]}, [])]
)
def test_frame_fallback(landing_case, monkeypatch, ranges, expected):
    ports, team = landing_case
    rec = {"batch": [dict(change_id=i, commit=i) for i in "AB"]}
    monkeypatch.setattr(placement, "_path_ranges", lambda *a: ranges)
    monkeypatch.setattr(placement, "_why_frames", lambda *a: "missing")
    monkeypatch.setattr(attribution, "squash_hunks", lambda p, t, c: {"a.py": [(1, 3) if c == "A" else (7, 9)]})
    assert placement.unowned_failure(ports, team, team.repo, rec, "test.py:1 a.py:8") == expected


def test_failure_includes_set_partners():
    members = [dict(change_id="A", v55_set="s"), dict(change_id="B", v55_set="s"), dict(change_id="C")]
    owned = {"A": ["a.py:1"]}
    failure._add_partners(members, owned)
    assert owned == {"A": ["a.py:1"], "B": []}


def test_removed_name_precedes_owner(landing_case, monkeypatch):
    ports, team = landing_case
    monkeypatch.setattr(
        attribution, "removed_name_members", lambda p, t, r, name: ["B"] if name == "Engine" else []
    )
    assert failure._routed(
        ports,
        team,
        team.repo,
        {},
        {"app": "A"},
        "a.rs:3 error[E0433]: failed to resolve: use of undeclared type `Engine`",
    ) == ["B"]


def test_code_read_view(landing_case):
    _, team = landing_case
    view, paths = owners.code_read_view(team, ["a.md", "roles/help.md", "a.py"])
    assert paths == ["roles/help.md", "a.py"]
    assert view.c("docs_only_suffixes", [".md"]) == [] and view.repo == team.repo


def test_comment_member_does_not_expand_g7(landing_case, monkeypatch):
    ports, team = landing_case
    commands = Mock(return_value=[("app", "run")])
    monkeypatch.setattr(owners.checks_plan, "g7_commands", commands)
    rec = dict(
        base="base",
        changed=["doc", "shared", "code"],
        batch=[dict(no_build=True, changed=["doc", "shared"]), dict(changed=["shared", "code"])],
    )
    owners.g7_steps(ports, team, team.repo, rec)
    assert commands.call_args.args[-1] == ["shared", "code"]
    assert rec["g7"] == commands.return_value


def test_owed_before_waiting_record_cleared(landing_case):
    ports, team = landing_case
    rec = {"change_id": "A", "position": "tip", "g7_placeless": ["first", "second"]}
    team.save_record(team.dir / LANDING_FILE, rec)
    path = team.dir / owed.OWED_FILE
    entries = []
    owed.owe_failures(ports, team, rec, ["second", "third"], path, entries)
    assert json.loads(ports.files.read_text(path)) == [{"landing": rec, "failures": ["first", "second", "third"]}]
    assert "g7_placeless" not in rec and json.loads(ports.files.read_text(team.dir / LANDING_FILE)) == rec


@pytest.mark.parametrize("origin", [None, "moved"])
def test_reset_waiting_landing(landing_case, monkeypatch, origin):
    ports, team = landing_case
    rec = {"base": "original", "batch": [{"change_id": "A"}, {"change_id": "B"}]}
    path = team.dir / LANDING_FILE
    team.save_record(path, rec)
    ports.history.reset_integration = Mock(return_value="visible")
    record = Mock()
    monkeypatch.setattr(reset, "record_positions", record)
    monkeypatch.setattr(owed, "off_path_fix_forward", Mock())
    assert reset.reset_landing(ports, team, rec, team.repo, origin, "land-change") == "visible"
    ports.history.reset_integration.assert_called_once_with(team.repo, team.integration, origin or "original")
    record.assert_called_once_with(ports, team, {"refs/heads/integration": "visible"}, "land-change")
    assert not ports.files.exists(path)


def test_held_zones(landing_case):
    ports, team = landing_case
    assert not records.held_zones(ports, team)
    team.save_record(team.dir / LANDING_FILE, {"batch": [{"zone": "web"}, {"zone": "app"}, {}]})
    assert records.held_zones(ports, team) == {"app", "web"}


def test_retry_gates(landing_case, monkeypatch):
    ports, team = landing_case
    assert retry.retry_gates_open(ports, team)
    ports.files.write_text(team.dir / POSITIONS_FILE, "bad")
    monkeypatch.setattr(retry, "current_positions", lambda *a: {"integration": "tip"})
    assert not retry.retry_gates_open(ports, team)
    ports.files.remove(team.dir / POSITIONS_FILE)
    ports.files.ensure_folder(team.dir / "restart")
    team.save_record(team.dir / "restart/queue-run.json", {})
    assert not retry.retry_gates_open(ports, team)


@pytest.mark.parametrize("value,zones", [("bad", []), ('{"app":"failed"}', ["app"])])
def test_retry_preserves_failed_record(landing_case, monkeypatch, capsys, value, zones):
    ports, team = landing_case
    path = team.dir / MOVES_FILE
    ports.files.write_text(path, value)
    move = Mock(side_effect=JjError("busy"))
    monkeypatch.setattr(retry.moves_advance, "move_zones_onto", move)
    monkeypatch.setattr(retry, "published_rows", lambda *a: [{"zone": "web"}])
    retry.retry_zone_moves(ports, team)
    move.assert_called_once_with(ports, team, "main", zones, published="web")
    assert ports.files.read_text(path) == value and capsys.readouterr().err.endswith("busy\n")


def test_move_notifications_reset(landing_case):
    ports, team = landing_case
    assert [report._record_sent(ports, team, "zone/app", value) for value in (["a"], ["a"], None, ["a"])] == [
        True,
        False,
        True,
        True,
    ]


def test_drain_json(landing_case, monkeypatch, capsys):
    ports, team = landing_case
    team.m["land"] = {"enabled": True}
    items = [{"kind": "squash", "name": "A", "zone": "app"}]
    monkeypatch.setattr(drain, "drain_items", lambda *a: items)
    with pytest.raises(SystemExit) as exc:
        drain.cmd_drain_check(ports, team, SimpleNamespace(json=True))
    assert exc.value.code == 3 and json.loads(capsys.readouterr().out) == {"open": items}


@pytest.mark.parametrize("enabled,loose", [(False, True), (True, True), (True, False)])
def test_zit_kind_selection(landing_case, monkeypatch, enabled, loose):
    import dan.landing.landing.zone_integration_steps as integration_steps

    ports, team = landing_case
    team.m["env"] = {"CODETEAM_KINDS_BY_NAME": str(int(enabled))}
    ports.loose_owned_tests = Mock(return_value=loose)
    monkeypatch.setattr(integration_steps, "lane_rec", lambda *a: {})
    monkeypatch.setattr(integration_steps, "zone_tests", lambda *a, **kw: [("zone", "z")])
    monkeypatch.setattr(integration_steps, "test_folders", lambda *a: [])
    monkeypatch.setattr(integration_steps, "unit_plan", lambda *a, **kw: None)
    monkeypatch.setattr(integration_steps, "root_run_step", lambda *a, **kw: ("root", "r"))
    steps = integration_steps.zone_integration_steps(ports, team, team.repo, "app", "post")
    assert steps == ([("root", "r")] if enabled and loose else [("zone", "z")])
    assert ports.loose_owned_tests.called is enabled


@pytest.mark.parametrize("truncated,total,usable", [(False, 21, True), (True, 21, False), (False, 22, False)])
def test_callee_completeness(landing_case, monkeypatch, truncated, total, usable):
    ports, team = landing_case
    monkeypatch.setattr(attribution, "function_ranges", lambda *a: [("test_call", 1, 30)])
    ports.graph = "codegraph"
    callees = [{"filePath": f"lib/{i}.py", "startLine": i} for i in range(1, 22)]
    definition = dict(callees=callees, total=total, truncated=truncated)
    reply = dict(callees=callees, total=len(callees), truncated=False, definitions=[definition])
    ports.run_tool = Mock(return_value=SimpleNamespace(returncode=0, stdout=json.dumps(reply)))
    result = attribution.failing_test_callees(ports, team, team.repo, "test.py", 5)
    assert (result[-1] == ("lib/21.py", 21)) if usable else result is None

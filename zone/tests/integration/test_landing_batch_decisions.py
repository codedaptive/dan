# codechi:test zit
"""Admission, failure routing and recovery of single and grouped landings."""

import json
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.checks import owners, owed
from dan.landing.folders import coordinators, validation
from dan.landing.folders.membership import zone_set
from dan.landing.folders.index_tool import CCTING_DB
from dan.landing.interface_changes import callers
from dan.landing.land_files import LANDING_FILE, MOVES_FILE, POSITIONS_FILE, RETIRED_SETS_DIR, SETS_FILE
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
    zone_integration_steps,
)
from dan.landing.moves import records, report, retry
from dan.landing.publication import backfill, reset
from dan.model.errors import JjError
from dan.model.process import Result
from dan.testing.g7_marker import g7_marker
from tests.unit.landing_cases import landing_case  # noqa: F401


@pytest.mark.parametrize(
    "order,outcome,in_set,attempts,line",
    [
        pytest.param(["A", "B", "C"], "skipped", False, ["A", "C"],
                     "skipped B: its partner A is out; it waits for the next batch", id="skipped-first"),
        pytest.param(["B", "A", "C"], "skipped", False, ["B", "A", "C"],
                     "off integration: B comes off with its partner A", id="skipped-after"),
        pytest.param(["B", "A", "C"], "conflicted", False, ["B", "A", "C"],
                     "off integration: B comes off with its partner A", id="conflicted-after"),
        pytest.param(["B", "A", "C"], "skipped", True, ["B", "A", "C"],
                     "off integration: B comes off with its partner A", id="set-member-skipped"),
    ],
)
def test_land_batch_head_partner_out(landing_case, monkeypatch, order, outcome, in_set, attempts, line):
    ports, team = landing_case
    zones = {"A": "alpha", "B": "bravo", "C": "charlie"}
    team.zones = {zone: [] for zone in zones.values()}
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    base = git.commit(repo, "base", allow_empty=True)
    git.update_ref(repo, "refs/heads/main", base)
    commit = git.commit_tree(repo, git.write_tree(repo), (base,), "joined\n\nRequest: wo-B")
    git.update_ref(repo, "refs/heads/zone/bravo", commit)
    team.save_record(team.wo_file("wo-B"), {"zone": "bravo", "joined": "now", "partners": ["alpha"]})
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base}})
    if in_set:
        team.save_record(team.dir / SETS_FILE, {"S": {"members": [{"zone": "alpha", "wo": "wo-A"}]}})
        ports.history.squash_out = Mock(return_value=None)
    ports.proc.programs["git"] = lambda call: (0, Result(0, b""))
    ports.ting, ports.graph, ports.which = "ccting", "codegraph", lambda tool: None
    ports.zone_set = partial(zone_set, ports)
    emitted, merged = [], []
    ports.emit = emitted.append

    def merge(p, t, change, change_id, zone):
        merged.append(change_id)
        if change_id == "A" and outcome == "skipped":
            raise SystemExit(5)
        return team.repo, change_id, SimpleNamespace(
            landed=change_id != "A", position=f"position-{change_id}", resolved=[]
        )

    monkeypatch.setattr(assemble.landing_merge, "land_under_zit_lock", merge)
    monkeypatch.setattr(assemble.approval_verify, "refuse_conflicted_landing", Mock())
    monkeypatch.setattr(assemble, "record_positions", Mock())
    reset_onto = Mock(return_value=base)
    monkeypatch.setattr(assemble.publication_reset, "reset_onto", reset_onto)
    _, rec = assemble.land_batch(ports, team, order, zones=zones)

    assert merged == attempts
    if order[0] == "B":
        reset_onto.assert_called_once_with(ports, team, team.repo, base)
    else:
        reset_onto.assert_not_called()
    assert line in emitted
    assert [member["change_id"] for member in assemble.split_landed(rec)[0]] == ["C"]


@pytest.mark.parametrize("changes,ended", [
    pytest.param(["A", "B"], True, id="all-landed"),
    pytest.param(["A"], False, id="one-out"),
])
def test_land_batch_retires_complete_sets(landing_case, monkeypatch, changes, ended):
    ports, team = landing_case
    zones = {"A": "alpha", "B": "bravo"}
    team.zones = {"alpha": [], "bravo": []}
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    base = git.commit(repo, "base", allow_empty=True)
    git.update_ref(repo, "refs/heads/main", base)
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base}})
    set_record = {"named": "t", "members": [
        {"zone": "alpha", "wo": "wo-A", "outcome": "released"},
        {"zone": "bravo", "wo": "wo-B", "outcome": "released"},
    ]}
    team.save_record(team.dir / SETS_FILE, {"S": set_record})
    ports.proc.programs["git"] = lambda call: (0, Result(0, b""))
    ports.ting, ports.graph, ports.which = "ccting", "codegraph", lambda tool: None
    ports.zone_set = partial(zone_set, ports)
    monkeypatch.setattr(assemble.folders_membership, "landing_set", lambda p, t, z:
                        {"name": "S", "zones": ["alpha", "bravo"]} if z in zones.values() else None)
    monkeypatch.setattr(assemble.landing_merge, "land_under_zit_lock", lambda p, t, change, cid, zone:
                        (team.repo, cid, SimpleNamespace(landed=True, position=f"position-{cid}", resolved=[])))
    monkeypatch.setattr(assemble, "record_positions", Mock())

    _, rec = assemble.land_batch(ports, team, changes, zones=zones)

    sets = json.loads(ports.files.read_text(team.dir / SETS_FILE))
    retired = team.dir / RETIRED_SETS_DIR / "S.retired.json"
    saved = json.loads(ports.files.read_text(team.dir / LANDING_FILE))
    assert rec.get("ended_sets", []) == (["S"] if ended else [])
    assert saved.get("ended_sets", []) == (["S"] if ended else [])
    if ended:
        assert "S" not in sets
        assert json.loads(ports.files.read_text(retired)) == set_record
    else:
        assert sets == {"S": set_record}
        assert not ports.files.exists(retired)


@pytest.mark.parametrize("missing,expected", [(None, ["B", "C", "A"]), ("app", ["B"]), ("core", ["B"])])
def test_queue_set_at_last_approval(landing_case, monkeypatch, missing, expected):
    ports, team = landing_case
    approved = {"app": (1, "A"), "web": (2, "B"), "core": (3, "C")}
    approved.pop(missing, None)
    monkeypatch.setattr(batch, "_approved", lambda p, t: approved)
    monkeypatch.setattr(
        batch.folders_membership, "landing_set", lambda p, t, z: None if z == "web" else {"zones": ["core", "app"]}
    )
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
    with pytest.raises(SystemExit) as exc:
        change.cmd_land_change(*landing_case, SimpleNamespace(change="A", all=True))
    assert exc.value.code == 2


@pytest.mark.parametrize(
    "guard,cause",
    [
        ("no_build", "land-change: A is landed and waits for its verdict"),
        ("g7_started", "land-change: G7 started at then (g7-run pid {pid})"),
        (None, None),
    ],
)
def test_add_to_waiting_batch(landing_case, monkeypatch, capsys, guard, cause):
    ports, team = landing_case
    rec = {"change_id": "A"}
    monkeypatch.setattr(assemble, "still_landed", lambda p, t, record: record)
    monkeypatch.setattr(batch, "batch_queue", lambda p, t: {"A": "app", "B": "web"})
    add = Mock()
    monkeypatch.setattr(assemble, "_add", add)
    if guard:
        rec.update(g7_marker(ports, "live") if guard == "g7_started" else {guard: True})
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
    team.m["land"] = {"orchestrator": "lead"}
    assert coordinators.v55_zones(team) == expected
    assert coordinators.zone_coordinator(team, "orc") == "lead"
    assert coordinators.zone_coordinator(team, "docs:w") == "lead"


@pytest.mark.parametrize("lookup", ["commit", "change"])
def test_first_existing_zone_and_no_match(landing_case, lookup, capsys):
    ports, team = landing_case
    team.zones = {"app": [], "web": []}
    find = integration.zone_at_commit if lookup == "commit" else coordinators.zone_for_squash
    ports.history_git = Mock(return_value=SimpleNamespace(stdout=""))
    ports.history.squash_out = Mock(return_value="same")
    ports.history.resolve_revision = Mock(return_value=("same", "same"))
    if lookup == "commit":
        assert find(ports, team, "missing", None) is None
    assert find(ports, team, "same", "inspect") == "app"
    with pytest.raises(SystemExit) as exc:
        find(ports, team, "missing", "inspect")
    assert exc.value.code == 5 and "inspect:" in capsys.readouterr().err


@pytest.mark.parametrize("lookup", ["commit", "change"])
@pytest.mark.parametrize("scenario,expected", [
    pytest.param("both", "app", id="zone-before-docs"),
    pytest.param("docs", "docs:docs-follow-107", id="docs-only"),
    pytest.param("plain", None, id="plain-zone-request"),
    pytest.param("missing", None, id="missing-work-order"),
])
def test_first_zone_and_no_match(landing_case, lookup, capsys, scenario, expected):
    ports, team = landing_case
    team.zones = {"app": [], "web": []}
    find = integration.zone_at_commit if lookup == "commit" else coordinators.zone_for_squash
    if scenario in ("both", "docs"):
        team.save_wo({"wo": "docs-follow-107", "zone": "orc", "workspace": "rwt-docs-follow-107"})
    elif scenario == "plain":
        team.save_wo({"wo": "APP1", "zone": "app", "goal": "g", "done": "d"})
    ports.history.squash_out = Mock(side_effect=lambda repo, folder, base, zone:
                                    "change-1" if scenario == "both" and zone == "zone/app" else None)
    ports.history.resolve_revision = Mock(return_value=("change-1", "commit-1"))
    ref = ("refs/wuji/request-squash/orc/rwt-docs-follow-107 commit-1\n"
           if scenario in ("both", "docs") else "refs/wuji/request-squash/app/rwt-APP1 commit-1\n")
    ports.history_git = lambda args, repo: SimpleNamespace(stdout=ref if args[0] == "for-each-ref" else "change-1\n")
    if expected is None:
        with pytest.raises(SystemExit) as exc:
            find(ports, team, "commit-1" if lookup == "commit" else "change-1", "inspect")
        assert exc.value.code == 5
        assert capsys.readouterr().err.strip() == (
            "inspect: no zone's squash out is at commit-1" if lookup == "commit"
            else "inspect: no zone's squash record holds change-1"
        )
    else:
        assert find(ports, team, "commit-1" if lookup == "commit" else "change-1", "inspect") == expected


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
    ports.files.write_text(index / CCTING_DB, "")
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


def test_blast_ignores_ccting_tree_index(landing_case):
    ports, team = landing_case
    folder = team.root / "work"
    for db in (folder / ".ccting/ccting.db", folder / ".codegraph/codegraph.db"):
        ports.files.ensure_folder(db.parent)
        ports.files.write_text(db, "")
    ports.ting, ports.graph, ports.which = "ccting", "codegraph", str
    ports.run_tool = Mock(return_value=SimpleNamespace(stdout='{"seeds": [], "impacted": []}'))

    label, result = blast.landing_blast(ports, team, folder, "base")
    assert ports.run_tool.call_args.args[0][0] == "codegraph"
    assert (label, result) == ("codegraph", ([], []))


def test_interface_changes_ignores_ccting_tree_index(landing_case, monkeypatch):
    ports, team = landing_case
    folder = team.root / "work"
    ports.files.ensure_folder(folder / ".ccting")
    ports.files.write_text(folder / ".ccting/ccting.db", "")
    ports.ting, ports.graph, ports.which = "ccting", "codegraph", str
    ports.merged_bases = set()
    ports.interface_blast = Mock(return_value=({"changed": [], "seeds": []}, None))
    monkeypatch.setattr(callers, "own_base", Mock(return_value="base"))

    assert callers.interface_changes(ports, team, {"tree": str(folder), "zone": "web"}) == {}
    ports.interface_blast.assert_called_once_with("codegraph", str(folder), "base")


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


@pytest.mark.parametrize("codegraph_db", [False, True], ids=["ting-only", "codegraph-not-installed"])
def test_unowned_failure_on_ting_tree(landing_case, codegraph_db):
    ports, team = landing_case
    folder = team.root / "work"
    ports.files.ensure_folder(folder / ".ccting")
    ports.files.write_text(folder / ".ccting/ccting.db", "")
    if codegraph_db:
        ports.files.ensure_folder(folder / ".codegraph")
        ports.files.write_text(folder / ".codegraph/codegraph.db", "")
    ports.ting, ports.graph = "ccting", "codegraph"
    ports.which = lambda tool: tool if tool != "codegraph" else None
    ports.git_history.patch = Mock(side_effect=[
        b"diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -8 +8 @@\n",
        b"diff --git a/b.py b/b.py\n--- a/b.py\n+++ b/b.py\n@@ -1 +1 @@\n",
    ])
    lines = []
    ports.emit = lines.append
    rec = {"batch": [{"change_id": "A", "commit": "A"}, {"change_id": "B", "commit": "B"}]}

    assert placement.unowned_failure(ports, team, folder, rec, "test.py:1 a.py:8") == ["A"]
    assert len(lines) == 1
    if codegraph_db:
        assert lines[0].startswith("codegraph not installed")
        assert "Ting index" not in lines[0]
    else:
        assert lines[0].startswith(f"Ting index in {folder}: ranges not read")
        assert "CodeGraph index" not in lines[0]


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
@pytest.mark.parametrize("ended", [True, False], ids=["ended-set", "unrelated-retired-set"])
def test_reset_waiting_landing(landing_case, monkeypatch, origin, ended):
    ports, team = landing_case
    rec = {"base": "original", "batch": [{"change_id": "A"}, {"change_id": "B"}]}
    if ended:
        rec["ended_sets"] = ["S"]
    set_record = {"named": "t", "members": [
        {"zone": "alpha", "wo": "wo-A", "outcome": "released"},
        {"zone": "bravo", "wo": "wo-B", "outcome": "released"},
    ]}
    retired = team.dir / RETIRED_SETS_DIR / "S.retired.json"
    ports.files.ensure_folder(retired.parent)
    team.save_record(retired, set_record)
    team.save_record(team.dir / SETS_FILE, {"other": {"named": "earlier", "members": []}})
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
    sets = json.loads(ports.files.read_text(team.dir / SETS_FILE))
    if ended:
        assert sets == {"other": {"named": "earlier", "members": []}, "S": set_record}
        assert not ports.files.exists(retired)
    else:
        assert sets == {"other": {"named": "earlier", "members": []}}
        assert json.loads(ports.files.read_text(retired)) == set_record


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


def test_backfill_order():
    row = {"zone": "app", "landed": "tip", "time": "then"}
    filled = backfill._with_wos(row, ["one", "two"])
    assert list(filled) == ["zone", "landed", "wos", "time"]
    assert filled["wos"] == ["one", "two"] and "wos" not in row


def test_drain_json(landing_case, monkeypatch, capsys):
    items = [{"kind": "squash", "name": "A", "zone": "app"}]
    monkeypatch.setattr(drain, "drain_items", lambda *a: items)
    with pytest.raises(SystemExit) as exc:
        drain.cmd_drain_check(*landing_case, SimpleNamespace(json=True))
    assert exc.value.code == 3 and json.loads(capsys.readouterr().out) == {"open": items}


@pytest.mark.parametrize("enabled,loose", [(False, True), (True, True), (True, False)])
def test_zit_kind_selection(landing_case, monkeypatch, enabled, loose):
    ports, team = landing_case
    team.zones["app"] = ["app"]
    team.m["env"] = {"CODETEAM_KINDS_BY_NAME": str(int(enabled))}
    ports.loose_owned_tests = Mock(return_value=loose)
    monkeypatch.setattr(zone_integration_steps, "lane_rec", lambda *a: {})
    monkeypatch.setattr(zone_integration_steps, "zone_tests", lambda *a, **kw: [("zone", "z")])
    monkeypatch.setattr(zone_integration_steps, "test_folders", lambda *a: [])
    monkeypatch.setattr(zone_integration_steps, "unit_plan", lambda *a, **kw: None)
    monkeypatch.setattr(zone_integration_steps, "root_run_step", lambda *a, **kw: ("root", "r"))
    steps = validation.zone_zit_steps(ports, team, team.repo, "app")
    assert steps == ([("root", "r")] if loose else [("zone", "z")])
    assert ports.loose_owned_tests.called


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

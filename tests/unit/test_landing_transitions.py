# codechi:test rit
"""Decision points between approval, the integration check and publication."""

import json
from functools import partial
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.approval import verify
from dan.landing.checks import comparison, plan, timing
from dan.landing.folders import membership
from dan.landing.land_files import LANDING_FILE, MOVES_FILE, SETS_FILE
from dan.landing.landing import backout, documentation, waiting
from dan.landing.moves import locks, report, review, save
from dan.landing.publication import batch, followups, single
from dan.model.history import ZoneMove


@pytest.mark.parametrize("retained", [True, False])
def test_approval_rechecked_under_lock(landing_case, monkeypatch, retained):
    ports, team = landing_case
    approved = {"commit_id": "old"}
    monkeypatch.setattr(verify, "approval_record", Mock(side_effect=[approved, approved if retained else None]))
    monkeypatch.setattr(verify, "made_after_approval", lambda *a: True)
    monkeypatch.setattr(verify, "kept_approval", lambda *a: ("re-record", "old"))

    def save(*args):
        with pytest.raises(BlockingIOError), locks.file_lock(ports, team.dir / "approvals.lock", wait=False):
            pytest.fail("approval write outside the lock")

    saved = Mock(side_effect=save)
    monkeypatch.setattr(verify, "save_kept_approval", saved)
    if retained:
        verify.check_landing_approval(ports, team, "A", "A", "app", "tip")
    else:
        with pytest.raises(SystemExit) as exc:
            verify.check_landing_approval(ports, team, "A", "A", "app", "tip")
        assert exc.value.code == 3
    assert saved.called is retained


def test_unfolded_fix_holds_approval(landing_case, monkeypatch, capsys):
    ports, team = landing_case
    ports.history.unchanged_since = Mock(return_value=True)
    monkeypatch.setattr(
        verify, "approval_record", lambda *a: dict(commit_id="tip", fix="patch", reviewed="tip", fix_request="R")
    )
    with pytest.raises(SystemExit) as exc:
        verify.check_landing_approval(ports, team, "A", "A", "app", "tip")
    assert exc.value.code == 3 and "fold app --fix R" in capsys.readouterr().err


@pytest.mark.parametrize("hold,reasons", [(["A"], []), (["A"], [" "]), ([], ["why"])])
def test_back_out_requires_one_reason_per_hold(landing_case, hold, reasons):
    ports, _ = landing_case
    with pytest.raises(SystemExit) as exc:
        backout._holds(ports, SimpleNamespace(hold=hold, because=reasons))
    assert exc.value.code == 2


@pytest.mark.parametrize(
    "diff,expected",
    [
        (None, False),
        (([], []), False),
        ((["doc.md"], []), True),
        ((["roles/read.md"], []), False),
        ((["a.py"], ["a.py"]), False),
    ],
)
def test_comment_only_squash(landing_case, monkeypatch, diff, expected):
    monkeypatch.setattr(documentation, "diff_code_files", lambda *a: diff)
    assert documentation.comment_only_squash(*landing_case, "tip") is expected


@pytest.mark.parametrize("cheap,whole,publish", [(True, True, True), (True, False, False), (False, True, False)])
def test_stamp_before_verdict(landing_case, monkeypatch, cheap, whole, publish):
    ports, team = landing_case
    rec = dict(change_id="A", commit="tip", base="base")
    events = []
    monkeypatch.setattr(waiting, "stamp_in_landing", lambda *a: events.append("stamp"))
    monkeypatch.setattr(documentation, "comment_only_squash", lambda *a: cheap)
    monkeypatch.setattr(waiting, "_whole_diff_comment_only", lambda *a: whole)
    monkeypatch.setattr(single, "publish_landing", lambda *a, **kw: events.append("publish"))
    monkeypatch.setattr(waiting.checks_owners, "g7_steps", lambda *a: events.append("wait"))
    waiting.wait_for_verdict(ports, team, "A", rec, team.repo, "land-change")
    assert events == ["stamp", "publish" if publish else "wait"]
    assert ("no_build" in rec) is publish


@pytest.mark.parametrize("command", ["make check # trailing", "cat <<'EOF'\nkeys\nEOF", "export X=one; make check"])
def test_printed_integration_block(landing_case, monkeypatch, capsys, command):
    ports, team = landing_case
    ports.zone_steps = Mock(return_value=[("app", command)])
    ports.here = team.repo
    ports.rit_roots = Mock()
    monkeypatch.setattr(plan.checks_owners, "g7_owner_zones", lambda *a: ["app"])
    monkeypatch.setattr(plan, "_check_steps", lambda *a: [])
    steps = plan.g7_commands(ports, team, team.repo, "base", ["a.py"])
    block = "( export GROUP=integration CODETEAM_TEST_GROUP=integration; " + command + "\n)"
    assert steps == [{"step": "app", "command": block}]
    assert f"--- G7 step 1 of 1: app ---\n{block}\n--- end of G7 step 1 ---" in capsys.readouterr().out


@pytest.mark.parametrize(
    "cause,runs,fault_count,stale,placed",
    [
        pytest.param("unknown", 1, 1, False, None, id="unreadable-lock"),
        pytest.param("unplaced-table:t1,t2", 1, 0, False, None, id="unplaced-table"),
        pytest.param("unplaced-table:t1", 1, 0, False, {"app"}, id="zones-and-cause-escalated"),
        pytest.param("unknown", 2, 1, False, None, id="rerun-no-repeat"),
        pytest.param(None, 1, 0, False, None, id="all-placed"),
        pytest.param(None, 1, 0, True, None, id="replan-clears-stale"),
    ],
)
def test_g7_unplaced_reach(landing_case, monkeypatch, cause, runs, fault_count, stale, placed):
    import json
    from pathlib import Path

    import dan.landing.reach.dependencies as dependencies
    from dan.paths.fault_log import fault_log_path

    ports, team = landing_case
    folder = team.repo
    team.zones = {"app": ["app"], "web": ["web"]}
    team.m = {"land": {"check": ""}, "lanes": [{"name": "app", "deps": []}, {"name": "web", "deps": []}]}
    ports.home = Path("/home/test")
    ports.here = Path("/tools")
    ports.rit_roots = Mock()
    ports.zone_tool = Mock(return_value=SimpleNamespace(scope_dirs=lambda tree, path, depth: [path]))
    ports.unscoped_reach = Mock(return_value={"app"} if cause is None else None)
    ports.zone_steps = lambda team, folder, zones, paths, **kw: [(zone, f"run {zone}") for zone in zones]
    for path in ("app/code.py", "web/code.py", "Cargo.lock"):
        ports.files.ensure_folder((folder / path).parent)
        ports.files.write_text(folder / path, "x")
    if cause and cause.startswith("unplaced-table"):
        monkeypatch.setattr(dependencies, "unscoped_answer", lambda *args: (placed, cause))
    rec = {
        "base": "base",
        "changed": ["app/code.py", "Cargo.lock"],
        "batch": [
            {"change_id": "squash-app", "changed": ["app/code.py"]},
            {"change_id": "squash-lock", "changed": ["Cargo.lock"]},
        ],
    }
    if stale:
        rec.update(unplaced=[{"squash": "squash-lock", "file": "Cargo.lock", "cause": "unknown"}],
                   reach_answer={"kits": ["web"]}, g7_second=[{"step": "web", "command": "run web"}],
                   g7_second_passed=True)
    for _ in range(runs):
        plan.checks_owners.g7_steps(ports, team, folder, rec)
    assert rec["g7"] == [{"step": "app", "command": "( export GROUP=integration CODETEAM_TEST_GROUP=integration; run app\n)"}]
    path = fault_log_path(ports.home)
    lines = ports.files.read_text(path).splitlines() if ports.files.exists(path) else []
    assert len(lines) == fault_count
    if lines:
        fault = json.loads(lines[0])
        assert fault["tool"] == "ccdan" and fault["folder"] == str(folder)
        assert all(token in fault["reason"] for token in ("squash-lock", "Cargo.lock", "unknown"))
    if cause is None:
        assert not {"unplaced", "reach_answer", "g7_second", "g7_second_passed"} & set(rec)
        assert team.notifications == []
    else:
        assert rec["unplaced"] == [{"squash": "squash-lock", "file": "Cargo.lock", "cause": cause}]
        assert len(team.notifications) == 1
        who, kind, text = team.notifications[0]
        assert who in ("orc", team.c("orchestrator", "orc")) and kind == "REQUEST"
        assert all(token in text for token in ("squash-lock", "Cargo.lock", cause))


def test_check_includes_dependent_zones(landing_case, monkeypatch):
    ports, team = landing_case
    reach = Mock(return_value=(["dep", "app"], []))
    monkeypatch.setattr(plan, "reach_with_unplaced", reach)
    slot = Mock(return_value=[("check", "cmd")])
    monkeypatch.setattr(plan.checks_slots, "g7_check_step", slot)
    assert (
        plan._check_steps(ports, team, team.repo, "base", ["doc.md", "a.py"], ["app", "web"], True)
        == slot.return_value
    )
    assert reach.call_args.args[-1] == ["a.py"]
    assert slot.call_args.args[-1] == ["app", "dep", "web"]


@pytest.mark.parametrize("build,expected", [(3, {"build": 3}), (True, {}), (None, {})])
def test_g7_record_time(build, expected):
    row = timing.record_row(
        "step", dict(time="1970-01-01T00:00:10+00:00", result="PASS", seconds=5, build_seconds=build)
    )
    assert row == dict(step="step", result="pass", seconds=5, ran=5, start=10, end=15, **expected)


def test_base_run_preserves_sets():
    members = [{"change_id": "A", "v55_set": "one"}, {"change_id": "B"}, {"change_id": "C", "v55_set": "one"}]
    assert comparison._groups(members) == [[members[0], members[2]], [members[1]]]


@pytest.mark.parametrize("failed", [False, True])
def test_published_batch_moves_once(landing_case, monkeypatch, failed):
    ports, team = landing_case
    members = [dict(zone=z, commit=z, change_id=z.upper()) for z in ("app", "web")]
    rec = dict(batch=members, base="base", time="now", g7_tested="tip", result_ids=["proof"])
    publish = Mock(side_effect=[SystemExit(3) if failed else None, None])
    moves = Mock()
    monkeypatch.setattr(single, "publish_landing", publish)
    monkeypatch.setattr(batch.publication_followups, "queue_zone_moves", moves)
    monkeypatch.setattr(batch.approval_storage, "mark_approval_published", Mock())
    try:
        batch._publish_members(ports, team, members, rec, team.repo, "land-verdict", "tip")
    except SystemExit as e:
        assert failed and e.code == 3
    else:
        assert not failed
    assert [call.args[2] for call in publish.call_args_list] == ["APP", "WEB"]
    for call, member in zip(publish.call_args_list, members, strict=True):
        assert call.args[3]["commit"] == member["commit"]
        assert call.kwargs == dict(recheck=False, published="tip", moves=False)
        assert call.args[3]["result_ids"] == ["proof"]
    moves.assert_called_once_with(ports, team, "app", "APP", "land-verdict")


def test_paused_move_notifies_once(landing_case, monkeypatch):
    ports, team = landing_case
    paused = dict(commit="tip", files=["a.py"], onto="base")
    monkeypatch.setattr(report, "_paused_replay", lambda *a: (team.repo, paused))
    move = ZoneMove("conflicted", {}, None, None, None)
    for _ in range(2):
        report.report_moved_zone(ports, team, "zone/app", move, "main", None, None)
    ((who, kind, text),) = team.notifications
    assert (who, kind) == ("Coord-app", "REQUEST")
    assert "tip: a.py" in text and "paused in" in text


@pytest.mark.parametrize("current,allowed", [("old", True), ("other", False), (None, False)])
def test_moved_approval_still_current(landing_case, monkeypatch, current, allowed):
    ports, team = landing_case
    monkeypatch.setattr(save.approval_storage, "approved_commit", lambda *a: current)
    record = Mock()
    assert save.rerecord_if_approved(ports, team, "app", "old", record) is allowed
    assert record.called is allowed


@pytest.mark.parametrize(
    "before,after,words",
    [(None, [], "unknown"), (["a"], ["a"], "no request joined"), (["a"], ["d", "b", "a"], "b, d")],
)
def test_moved_review_names(landing_case, monkeypatch, before, after, words):
    ports, team = landing_case
    monkeypatch.setattr(followups, "squash_wos", Mock(side_effect=[before, after]))
    review.ask_moved_review(ports, team, "zone/app", "A", "main", "old", "tip")
    ((to, kind, text),) = team.notifications
    assert (to, kind) == ("Kong", "REQUEST") and words in text and "show A --since-approval" in text


def test_close_leftovers_only_after_publish(landing_case):
    from dan.paths.landing import PUBLISHED_FILE

    ports, team = landing_case
    team.save_record(team.dir / followups.FIXES_FILE, {"open": [], "old": [], "current": []})
    ports.files.write_text(
        team.dir / PUBLISHED_FILE,
        '{"change_id":"old","landed":"first"}\n{"change_id":"current"}\n{"change_id":"old","landed":"last"}\n',
    )
    assert followups._leftovers(ports, team, "current") == [{"change_id": "old", "landed": "last"}]


@pytest.mark.parametrize("work_orders,bound", [(None, True), ([], False), (["other"], False), (["wanted"], True)])
def test_set_binds_only_its_requests(landing_case, monkeypatch, work_orders, bound):
    from dan.landing.folders import membership

    monkeypatch.setattr(membership.landing_integration, "zone_squash_commit", lambda *a: "tip")
    monkeypatch.setattr(followups, "squash_wos", lambda *a: work_orders)
    assert membership._bound(*landing_case, "app", [{"zone": "web", "wo": "wanted"}]) is bound


def test_drop_latest_round_only(landing_case):
    import json
    from dan.landing.approval import returns

    ports, team = landing_case
    path = team.dir / "sent-back/A.json"
    ports.files.ensure_folder(path.parent)
    first = dict(zone="app", commit_id="old", findings=[])
    team.save_record(path, dict(first, commit_id="tip", earlier=[first], change_id="A"))
    args = SimpleNamespace(change="A", reason="outdated")
    returns.cmd_sent_back_drop(ports, team, args)
    row = json.loads(ports.files.read_text(path))
    assert row["earlier"] == [first] and row["dropped"]["reason"] == "outdated"
    with pytest.raises(SystemExit) as error:
        returns.cmd_sent_back_drop(ports, team, args)
    assert error.value.code == 5


@pytest.mark.parametrize("held", [False, True])
def test_withdraw_guard(landing_case, monkeypatch, held):
    from contextlib import nullcontext
    from dan.landing.approval import accept as approval_accept
    from dan.landing.approval import withdraw

    ports, team = landing_case
    ports.history.zit_lock = Mock(return_value=nullcontext())
    ports.history.squash_out = Mock(return_value="A")
    ports.history.withdraw = Mock(side_effect=lambda *a, **kw: kw["keep"]("tip"))
    if held:
        team.save_record(team.dir / LANDING_FILE, dict(change_id="A"))
    monkeypatch.setattr(approval_accept, "commit_on_base", lambda *a: True)
    with pytest.raises(SystemExit) as error:
        withdraw._withdraw_under_zit_lock(
            ports, team, SimpleNamespace(zone="app", reason="later"), team.repo, "main"
        )
    assert error.value.code == 5 and ports.history.withdraw.called is not held
    assert not ports.files.exists(team.dir / "withdrawn/A.json")


@pytest.mark.parametrize("grouped", [True, False])
@pytest.mark.parametrize("step", ["land-change", "land-verdict"])
@pytest.mark.parametrize("position,reset_commit", [("new-origin", "new-origin"), (None, "reset-commit")])
def test_refused_publish_resets_to_new_origin(landing_case, monkeypatch, grouped, step, position, reset_commit):
    from dan.model.publish_unmoved import PublishUnmoved

    ports, team = landing_case
    refused = PublishUnmoved("main", "old-origin", position, "origin moved")
    monkeypatch.setattr(single.gate, "publish", lambda *a, **kw: ([], refused, None))
    reset = Mock(return_value=reset_commit)
    monkeypatch.setattr(single.publication_reset, "reset_landing", reset)
    monkeypatch.setattr(single.checks_owed, "file_placeless", Mock())
    monkeypatch.setattr(ports, "emit", Mock())
    member = dict(zone="app", change_id="A")
    rec = {"batch": [member, dict(zone="web", change_id="B")]} if grouped else member
    with pytest.raises(SystemExit) as exc:
        if grouped:
            batch.publish_batch(ports, team, rec, team.repo, step)
        else:
            single.publish_landing(ports, team, "A", rec, team.repo, step)
    assert exc.value.code == 3
    reset.assert_called_once_with(ports, team, rec, team.repo, origin=position, step=step)
    (text,), kwargs = ports.emit.call_args
    assert kwargs["file"] is ports.stderr()
    assert f"integration reset to {reset_commit}" in text
    assert "reset to None" not in text


@pytest.mark.parametrize("how", ["stamp", "sets-file", "sets-file-stamp", "head-partner"])
def test_publish_batch_sends_partners_out(landing_case, monkeypatch, how):
    ports, team = landing_case
    members = [dict(change_id=cid, zone=zone, commit=f"squash-{cid}") for cid, zone in zip("ABC", ("alpha", "bravo", "charlie"))]
    team.zones = {member["zone"]: [] for member in members}
    ports.zone_set = partial(membership.zone_set, ports)
    if how in ("stamp", "sets-file-stamp"):
        members[0]["v55_set"] = members[1]["v55_set"] = "pair"
    if how in ("sets-file", "sets-file-stamp"):
        team.save_record(team.dir / SETS_FILE, {"pair": {"members": [{"zone": "alpha", "wo": "wo-A"},
                                                                     {"zone": "bravo", "wo": "wo-B"}]}})
    if how == "head-partner":
        git, repo = ports.git_history, str(team.repo)
        git.init(repo)
        base = git.commit(repo, "base", allow_empty=True)
        git.update_ref(repo, "refs/heads/main", base)
        git.update_ref(repo, "refs/heads/zone/bravo",
                       git.commit_tree(repo, git.write_tree(repo), (base,), "joined\n\nRequest: wo-B"))
        team.save_record(team.wo_file("wo-B"), {"zone": "bravo", "joined": "now", "partners": ["alpha"]})
    rec = {"batch": members, "base": "base", "position": "position"}
    monkeypatch.setattr(batch.gate, "publish", lambda *a, **kw: ([members[0]], None, None))
    monkeypatch.setattr(batch.publication_reset, "reset_landing", Mock(return_value="base"))
    relanded = []
    monkeypatch.setattr(batch.landing_unapproved, "reland_rest",
                        lambda p, t, rest, step: relanded.append([m["change_id"] for m in rest]) or True)
    emitted = []
    ports.emit = emitted.append
    batch.publish_batch(ports, team, rec, team.repo)
    notes = [text for to, kind, text in team.notifications if to == "Coord-bravo" and kind == "NOTE"]
    if how == "sets-file":
        assert notes == []
        assert not any(line.startswith("not published B:") for line in emitted)
        assert relanded == [["B", "C"]]
    else:
        assert len(notes) == 1 and "B" in notes[0] and "A" in notes[0]
        assert any(line.startswith("not published B:") for line in emitted)
        assert relanded == [["C"]]
    assert not any(to == "Coord-charlie" for to, _, _ in team.notifications)


def test_publish_withdraws_void_rework(landing_case, monkeypatch):
    from contextlib import nullcontext
    from dan.paths.landing import PUBLISHED_FILE

    ports, team = landing_case
    ports.files.write_text(team.dir / PUBLISHED_FILE, '{"change_id":"A"}\n')
    ports.git_history.refs = Mock(return_value={"refs/wuji/squash/app": "reworked"})
    ports.git_history.trailer = Mock(return_value="A")
    ports.history.zit_lock = Mock(return_value=nullcontext())
    ports.history.withdraw = Mock()
    ports.output = Mock()
    monkeypatch.setattr(single, "recorded_base", Mock(return_value="target"))
    monkeypatch.setattr(single.gate, "publish", Mock(return_value=([], None, "target")))
    for name in ("record_positions", "queue_docs_job", "end_published_set", "file_held_findings",
                 "file_squash_fix_forwards", "notify_dependents", "ask_review"):
        monkeypatch.setattr(single, name, Mock())
    monkeypatch.setattr(single.approval_storage, "mark_approval_published", Mock())
    monkeypatch.setattr(single.publication_rows, "published_row", Mock(return_value={}))
    monkeypatch.setattr(single.publication_journal, "append_published_row", Mock())
    monkeypatch.setattr(single.checks_owed, "close_landing", Mock())
    monkeypatch.setattr(single.publication_followups, "close_published_fixes", Mock())
    rec = dict(zone="app", change_id="A", commit="landed")
    single.publish_landing(ports, team, "A", rec, team.repo, moves=False)
    lines = [call.args[0] for call in ports.output.call_args_list]
    assert any("withdrew void rework" in line and "refs/archive/squash/A" in line for line in lines)
    ports.history.withdraw.assert_called_once()


@pytest.mark.parametrize("scenario", [
    pytest.param("no-recorded-base", id="no-recorded-base"),
    pytest.param("verdict-pass-resume", id="verdict-pass-resume"),
    pytest.param("batch-member", id="batch-member"),
    pytest.param("batch-no-recorded-base", id="batch-no-recorded-base"),
])
def test_publish_follows_checked_out_base(landing_case, monkeypatch, scenario):
    ports, team = landing_case
    member = dict(zone="app", change_id="A", commit="landed", base="B")
    follow = Mock()
    for module in (single, batch):
        monkeypatch.setattr(module, "recorded_base", Mock(return_value=None))
        monkeypatch.setattr(module, "follow_checked_out_base", follow)
        monkeypatch.setattr(module, "record_positions", Mock())
        monkeypatch.setattr(module, "move_live_checkout", Mock())
    monkeypatch.setattr(single.gate, "publish", Mock(return_value=([], None, "T")))
    for name in ("queue_docs_job", "end_published_set", "file_held_findings", "file_squash_fix_forwards",
                 "notify_dependents", "ask_review", "clear_void_squash_ref"):
        monkeypatch.setattr(single, name, Mock())
    monkeypatch.setattr(single.approval_storage, "mark_approval_published", Mock())
    monkeypatch.setattr(single.publication_rows, "published_row", Mock(return_value={}))
    monkeypatch.setattr(single.publication_journal, "append_published_row", Mock())
    monkeypatch.setattr(single.publication_journal, "pack_refs", Mock())
    monkeypatch.setattr(single.checks_owed, "close_landing", Mock())
    monkeypatch.setattr(single.publication_followups, "close_published_fixes", Mock())
    monkeypatch.setattr(batch.moves_records, "mark_published_moves", Mock())
    monkeypatch.setattr(batch.checks_owed, "off_path_fix_forward", Mock())
    monkeypatch.setattr(batch.checks_owed, "file_placeless", Mock())
    monkeypatch.setattr(batch, "_publish_members", Mock())
    if scenario == "batch-no-recorded-base":
        batch.publish_batch(ports, team, {"batch": [member], "base": "B"}, team.repo)
    elif scenario == "verdict-pass-resume":
        single.publish_landing(ports, team, "A", member, team.repo, published="T", moves=False)
    elif scenario == "batch-member":
        single.publish_landing(ports, team, "A", member, team.repo, recheck=False, published="T", moves=False)
    else:
        single.publish_landing(ports, team, "A", member, team.repo, moves=False)
    if scenario == "batch-member":
        follow.assert_not_called()
    else:
        follow.assert_called_once_with(ports, team, "B", "T", "A")


@pytest.mark.parametrize("previous", [None, {"change_id": "B", "zone": "web", "commit": "prior", "base": "base"}])
def test_move_during_admission_restores_record(landing_case, monkeypatch, previous):
    import json
    from dan.landing.landing import merge

    ports, team = landing_case
    path = team.dir / LANDING_FILE
    if previous:
        team.save_record(path, previous)
    monkeypatch.setattr(merge.landing_integration, "zone_squash_commit", Mock(side_effect=["old", "old", "new"]))
    monkeypatch.setattr(merge.landing_integration, "zone_squash", lambda *a: "A")
    monkeypatch.setattr(merge.landing_integration, "integration_folder", lambda *a: team.repo)
    monkeypatch.setattr(merge.landing_prepare, "clean_integration_folder", Mock())
    monkeypatch.setattr(merge.landing_prepare, "integration_onto_base", Mock())
    monkeypatch.setattr(verify, "check_landing_approval", Mock())
    evidence = Mock()
    monkeypatch.setattr(merge, "add_evidence", evidence)
    with pytest.raises(SystemExit) as error:
        merge.land_under_zit_lock(ports, team, "A", "A", "app")
    assert error.value.code == 5
    evidence.assert_called_once_with(ports, team, "approval", "old")
    assert (json.loads(ports.files.read_text(path)) if ports.files.exists(path) else None) == previous


@pytest.mark.parametrize("zones", [["app"], ["app", "app"], ["bad", "web"], ["app", "web"]])
def test_set_zone_guards(landing_case, zones):
    from dan.landing.folders.set_command import _check_zones

    ports, team = landing_case
    team.zones = {"app": [], "web": []}
    sets = {"pair": {"members": [{"zone": "app"}, {"zone": "web"}]}}
    with pytest.raises(SystemExit) as error:
        _check_zones(ports, team, "new", zones, sets)
    assert error.value.code == 2
    _check_zones(ports, team, "pair", ["app", "web"], sets)


@pytest.mark.parametrize("approved,kept", [(None, None), ("old", None), ("old", ("re-record", "old"))])
def test_moved_squash_review(landing_case, monkeypatch, approved, kept):
    ports, team = landing_case
    check = Mock(return_value=kept)
    monkeypatch.setattr(review, "kept_approval", check)
    rerecord, ask = Mock(), Mock()
    monkeypatch.setattr(save, "rerecord_if_approved", rerecord)
    monkeypatch.setattr(review, "ask_moved_review", ask)
    review.keep_moved_approval(
        ports, team, "zone/app", ZoneMove("moved", {}, "changed", "tip", None), "main", "A", approved
    )
    assert check.called is bool(approved)
    assert rerecord.called is bool(kept)
    assert ask.called is (kept is None)


@pytest.mark.parametrize("change", ["missing", None])
def test_damaged_finding_does_not_hide_good_round(landing_case, change):
    from dan.landing.approval import returns

    ports, team = landing_case
    folder = team.dir / "sent-back"
    ports.files.ensure_folder(folder)
    row = {
        "change_id": "A",
        "zone": "app",
        "commit_id": "tip",
        "findings": [{"where": "a:1", "severity": 2, "what": "fix"}],
    }
    team.save_record(folder / "A.json", row)
    if change is None:
        row["change_id"] = None
    else:
        del row["findings"][0]["what"]
    team.save_record(folder / "B.json", row)
    assert [r["change_id"] for r in returns.sent_back_open(ports, team, None)] == ["A"]


@pytest.mark.parametrize("unavailable", [True, False])
def test_publish_notifies_other_zones(landing_case, monkeypatch, capsys, unavailable):
    ports, team = landing_case
    reach = Mock(side_effect=OSError("offline")) if unavailable else Mock(return_value=(["web", "app", "core"], []))
    monkeypatch.setattr(single, "reach_with_unplaced", reach)
    rec = dict(change_id="A", zone="app", base="before", changed=["a.py", "b.py"])
    single.notify_dependents(ports, team, team.repo, rec, "main", "tip")
    if unavailable:
        assert not team.notifications and "publish NOTEs not sent: offline" in capsys.readouterr().err
    else:
        assert [who for who, kind, text in team.notifications if kind == "NOTE" and "a.py, b.py" in text] == [
            "Coord-web",
            "Coord-core",
        ]


@pytest.mark.parametrize("prior", [None, "failed: offline", "later"])
def test_failed_move_records_each_transition(landing_case, prior):
    from dan.landing.moves.advance import _kept_value

    notes = {}
    move = ZoneMove("failed", {}, None, None, "offline")
    status = _kept_value(*landing_case, notes, "zone/app", move, prior, "", ("main", None, None), False)
    assert status == "failed: offline"
    assert notes == ({} if prior == status else {status: ["app"]})


@pytest.mark.parametrize("waiting", [True, False])
def test_move_rechecks_hold_under_lock(landing_case, waiting):
    from contextlib import nullcontext
    from dan.landing.moves.advance import hold_checked

    ports, team = landing_case
    ports.history.ZIT_LOCK_PREFIX = "zit-"
    ports.history._try_exclusive = lambda path: nullcontext(True)
    stopped = set()
    check = hold_checked(ports, team, ["zone/app"], stopped, team.dir / MOVES_FILE, {})
    if waiting:
        team.save_record(team.dir / LANDING_FILE, {"zone": "app"})
    with check(team.dir / "zit-zone%2Fapp.lock") as free:
        assert free is not waiting
        with pytest.raises(BlockingIOError), locks.file_lock(ports, team.dir / "v55-hold-app.lock", wait=False):
            pytest.fail("move did not hold the zone lock")
    assert stopped == ({"app"} if waiting else set())


@pytest.mark.parametrize(
    "subjects,clean,current,approved",
    [
        ([], True, "tip", False),
        (["docs: follow squash A", "code"], True, "tip", False),
        (["docs: follow squash A"], False, "tip", False),
        (["docs: follow squash A"], True, "tip", True),
        pytest.param(["docs: follow squash A"], True, "newer", None, id="moved"),
    ],
)
def test_docs_seat_approval(landing_case, monkeypatch, capsys, subjects, clean, current, approved):
    from dan.landing.landing import integration, membership

    ports, team = landing_case
    ports.history.would_merge = Mock(return_value=SimpleNamespace(clean=clean))
    monkeypatch.setattr(documentation, "comment_only_squash", lambda *a: True)
    monkeypatch.setattr(integration, "zone_squash_commit", lambda *a: current)
    record = Mock()
    monkeypatch.setattr(membership.approval_storage, "save_approval", record)
    monkeypatch.setattr(membership, "ready_to_builder", Mock())
    made = SimpleNamespace(change_id="A", commit_id="tip")
    if approved is None:
        with pytest.raises(SystemExit) as exc:
            membership.docs_seat_squash(ports, team, "app", subjects, made)
        assert exc.value.code == 5
        assert "app's squash moved from tip to newer" in capsys.readouterr().err
    else:
        assert membership.docs_seat_squash(ports, team, "app", subjects, made) is approved
    assert record.called is bool(approved)


@pytest.mark.parametrize(
    "result,expected", [(True, None), (None, "later"), (False, "failed: zone folder not refreshed")]
)
def test_refresh_moved_folder(landing_case, monkeypatch, result, expected):
    from dan.landing.moves import worktree

    ports, team = landing_case
    widen = Mock(return_value=result)
    monkeypatch.setattr(worktree, "widen_zone_folder", widen)
    notes = {}
    assert worktree.refresh_moved_zone(ports, team, notes, "app", team.repo, "failed", "") == expected
    widen.assert_called_once_with(ports, team, "app", team.repo, wait=True)
    assert bool(notes) is (result is False)


@pytest.mark.parametrize("affected,expected", [(None, None), (["unknown"], None), (["test_web.py"], ["web"])])
def test_g7_owner_fallback(landing_case, monkeypatch, affected, expected):
    from dan.landing.checks import owners

    ports, team = landing_case
    team.zones = {"web": []}
    team.m["land"] = {"test_owners": "owners"}
    monkeypatch.setattr(owners, "_affected", lambda *a: affected)
    monkeypatch.setattr(owners, "path_test_owner", lambda p, t, path: "web" if path == "test_web.py" else None)
    assert owners.g7_owner_zones(ports, team, team.repo, ["a.py"]) == expected


@pytest.mark.parametrize(
    "batch,kits,reason,unplaced,answer,refused",
    [
        pytest.param("B", ["web"], None, True, {"kits": ["web"]}, False, id="kits-recorded"),
        pytest.param("A", ["app"], None, True, None, True, id="kit-without-steps-refused"),
        pytest.param("A", ["none"], "not relevant", True, {"none": "not relevant"}, False, id="none-with-reason"),
        pytest.param("A", ["none"], None, True, None, True, id="none-without-reason-refused"),
        pytest.param("A", ["missing"], None, True, None, True, id="unknown-kit-refused"),
        pytest.param("A", ["web"], None, False, None, True, id="no-unplaced-refused"),
        pytest.param("missing", ["web"], None, True, None, True, id="unknown-batch-refused"),
    ],
)
def test_reach_answer(landing_case, batch, kits, reason, unplaced, answer, refused):
    from pathlib import Path
    from dan.landing.checks.reach_answer import cmd_reach_answer

    ports, team = landing_case
    team.zones = {"app": ["app"], "web": ["web"]}
    team.m = {"land": {"check": ""}, "lanes": [{"name": "app"}, {"name": "web"}]}
    ports.here = Path("/tools")
    ports.rit_roots = Mock()
    ports.tree_files = lambda team, folder: []
    ports.zone_steps = lambda team, folder, zones, paths, **kw: [(zone, f"run {zone}") for zone in zones if zone != "app"]
    rec = {"base": "base", "batch": [{"change_id": "A", "zone": "app"}, {"change_id": "B", "zone": "web"}]}
    if unplaced:
        rec["unplaced"] = [{"squash": "A", "file": "Cargo.lock", "cause": "unknown"}]
    path = team.dir / LANDING_FILE
    team.save_record(path, rec)
    before = ports.files.read_text(path)
    args = SimpleNamespace(batch=batch, kits=kits, reason=reason)
    if refused:
        with pytest.raises(SystemExit) as error:
            cmd_reach_answer(ports, team, args)
        assert error.value.code == 5
        assert ports.files.read_text(path) == before
    else:
        cmd_reach_answer(ports, team, args)
        saved = json.loads(ports.files.read_text(path))
        assert saved["reach_answer"] == answer
        if kits == ["none"]:
            assert "g7_second" not in saved
        else:
            assert saved["g7_second"]
            assert [step["step"] for step in saved["g7_second"]] == ["web"]
            assert all("run web" in step["command"] for step in saved["g7_second"])


@pytest.mark.parametrize(
    "unplaced,answer,second_passed,refused",
    [
        pytest.param(True, None, None, True, id="no-answer-refused"),
        pytest.param(True, {"kits": ["web"]}, None, True, id="kits-second-not-run-refused"),
        pytest.param(True, {"kits": ["web"]}, True, False, id="kits-second-passed-publishes"),
        pytest.param(True, {"none": "not relevant"}, None, False, id="none-publishes"),
        pytest.param(False, None, None, False, id="no-unplaced-publishes"),
    ],
)
def test_g8_waits_for_reach_answer(landing_case, unplaced, answer, second_passed, refused):
    from dan.landing.publication.gate import publish
    from dan.model.process import Result

    ports, team = landing_case
    ports.proc.programs["git"] = lambda call: (0, Result(0, ports.history.wuji.integration.encode() + b"\n"))
    ports.landing_members = lambda rec: rec["batch"]
    ports.git_history.worktrees = lambda repo: []
    ports.history.publish = Mock(return_value="published-tip")
    rec = {"base": "base", "batch": [{"change_id": "A", "zone": "app", "commit": "tip"}]}
    if unplaced:
        rec["unplaced"] = [{"squash": "A", "file": "Cargo.lock", "cause": "unknown"}]
    if answer is not None:
        rec["reach_answer"] = answer
    if second_passed is not None:
        rec["g7_second_passed"] = second_passed
    if refused:
        with pytest.raises(SystemExit) as error:
            publish(ports, team, rec, team.repo, "base", recheck=False, passed=True, comments=False, no_new_failure=False)
        assert error.value.code == 3
        ports.history.publish.assert_not_called()
    else:
        result = publish(ports, team, rec, team.repo, "base", recheck=False, passed=True, comments=False, no_new_failure=False)
        assert result == ([], None, "published-tip")
        ports.history.publish.assert_called_once_with(team.repo, "main", "integration", "base")


@pytest.mark.parametrize("installed", [True, False], ids=["ting-installed", "ting-not-installed"])
def test_g7_owner_zones_on_ting_tree(landing_case, installed):
    from dan.landing.checks import owners

    ports, team = landing_case
    folder = team.root / "work"
    ports.files.ensure_folder(folder / ".ccting")
    ports.files.write_text(folder / ".ccting/ccting.db", "")
    ports.ting, ports.graph = "ccting", "codegraph"
    ports.which = lambda tool: tool if installed and tool == "ccting" else None
    team.zones = {"web": []}
    team.m["land"] = {"test_owners": "owners"}
    ports.files.write_text(team.repo / "owners", '{"lanes": {"web": ["test_web"]}}')
    ports.run_tool = Mock(return_value=SimpleNamespace(returncode=0, stdout='{"affectedTests": ["test_web.py"]}'))
    lines = []
    ports.emit = lines.append

    result = owners.g7_owner_zones(ports, team, folder, ["a.py"])
    if installed:
        assert result == ["web"]
        ports.run_tool.assert_called_once_with(["ccting", "affected", "-p", str(folder), "-j", "a.py"])
    else:
        assert result is None
        assert any("ccting not installed" in line and "no CodeGraph index" not in line for line in lines)

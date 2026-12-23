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
from dan.landing.land_files import LANDING_FILE, SETS_FILE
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


def test_check_includes_dependent_zones(landing_case, monkeypatch):
    ports, team = landing_case
    reach = Mock(return_value=["dep", "app"])
    monkeypatch.setattr(plan, "reach", reach)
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
    assert membership._bound(*landing_case, "app", [{"wo": "wanted"}]) is bound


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
def test_refused_publish_resets_to_new_origin(landing_case, monkeypatch, grouped, step):
    ports, team = landing_case
    refused = SimpleNamespace(position="new-origin")
    monkeypatch.setattr(single.gate, "publish", lambda *a, **kw: ([], refused, None))
    reset = Mock()
    monkeypatch.setattr(single.publication_reset, "reset_landing", reset)
    monkeypatch.setattr(single.checks_owed, "file_placeless", Mock())
    member = dict(zone="app", change_id="A")
    rec = {"batch": [member, dict(zone="web", change_id="B")]} if grouped else member
    with pytest.raises(SystemExit) as exc:
        if grouped:
            batch.publish_batch(ports, team, rec, team.repo, step)
        else:
            single.publish_landing(ports, team, "A", rec, team.repo, step)
    assert exc.value.code == 3
    reset.assert_called_once_with(ports, team, rec, team.repo, origin="new-origin", step=step)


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
    reach = Mock(side_effect=OSError("offline")) if unavailable else Mock(return_value=["web", "app", "core"])
    monkeypatch.setattr(single, "reach", reach)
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
    check = hold_checked(ports, team, ["zone/app"], stopped)
    if waiting:
        team.save_record(team.dir / LANDING_FILE, {"zone": "app"})
    with check(team.dir / "zit-zone%2Fapp.lock") as free:
        assert free is not waiting
        with pytest.raises(BlockingIOError), locks.file_lock(ports, team.dir / "v55-hold-app.lock", wait=False):
            pytest.fail("move did not hold the zone lock")
    assert stopped == ({"app"} if waiting else set())


@pytest.mark.parametrize(
    "subjects,clean,approved",
    [
        ([], True, False),
        (["docs: follow squash A", "code"], True, False),
        (["docs: follow squash A"], False, False),
        (["docs: follow squash A"], True, True),
    ],
)
def test_docs_seat_approval(landing_case, monkeypatch, subjects, clean, approved):
    from dan.landing.landing import membership

    ports, team = landing_case
    ports.history.would_merge = Mock(return_value=SimpleNamespace(clean=clean))
    monkeypatch.setattr(documentation, "comment_only_squash", lambda *a: True)
    record = Mock()
    monkeypatch.setattr(membership.approval_storage, "save_approval", record)
    monkeypatch.setattr(membership, "ready_to_builder", Mock())
    made = SimpleNamespace(change_id="A", commit_id="tip")
    assert membership.docs_seat_squash(ports, team, "app", subjects, made) is approved
    assert record.called is approved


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

# codechi:test zit
"""Each way out of the queue records its own reason and keeps the work recoverable."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue import commands, entries
from dan.landing.review import conflicts, verdicts
from dan.testing.landing_review import review_case


@pytest.mark.parametrize("removal, expected", [
    pytest.param("cancel-reason", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "cancelled",
        "reason": "superseded by w2", "by": "Coord-land",
    }, id="cancel-with-reason"),
    pytest.param("cancel-orc", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "cancelled",
        "reason": "no reason given", "by": "Coord-land",
    }, id="cancel-orc"),
    pytest.param("cancel-none", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "cancelled",
        "reason": "no reason given", "by": "Coord-land",
    }, id="cancel-without-reason"),
    pytest.param("conflict", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "conflict",
        "reason": "conflict in a.py, b.py",
    }, id="conflict"),
    pytest.param("stale", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "set aside",
        "reason": "no current Stage 2 or Stage 3 record; moved to queue-stale",
    }, id="stale-record"),
    pytest.param("missing", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "set aside",
        "reason": "names work orders with no record; moved to queue-stale",
    }, id="missing-work-order"),
    pytest.param("unreadable", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["(unreadable entry)"], "result": "set aside",
        "reason": "cannot be read as a queue entry; moved to queue-stale",
    }, id="unreadable-entry"),
    pytest.param("review", {
        "time": "2026-11-21T12:41:00-06:00", "wos": ["w"], "result": "review findings",
        "reason": "Stage 3 findings by Kong", "findings": ["F-1"],
    }, id="review-findings"),
])
def test_removed_queue_entry_is_logged(shared_files, monkeypatch, removal, expected):
    team, ports = review_case(shared_files)
    if removal in ("stale", "missing", "unreadable"):
        team.m["seats"] = {"orchestrator": "Orc-Dan2x"}
    ports.actor = "Coord-land"
    for module in (commands, entries, conflicts, verdicts):
        monkeypatch.setattr(module, "now", lambda p: "2026-11-21T12:41:00-06:00")
    rec = {"wo": "w", "zone": "orc" if removal == "cancel-orc" else "land", "queued": True}
    if removal != "missing":
        team.save_wo(rec)
    entry = team.dir / "queue/2026-w.json"
    data = {"wo": "w", "wos": ["w"], "tip": "tip", "base": "base", "zones": ["land"]}
    shared_files.write_text(entry, "{not json" if removal == "unreadable" else json.dumps(data))
    if removal.startswith("cancel"):
        reason = "superseded by w2" if removal == "cancel-reason" else None
        commands.cmd_land_cancel(team, SimpleNamespace(wo="w", reason=reason), ports=ports)
        if removal == "cancel-orc":
            assert team.notify.call_args.args[:2] == ("Orchestrator", "NOTE")
        assert "taken out of the landing queue" in team.notify.call_args.args[2]
        assert "queued" not in team.wo("w")
    elif removal == "conflict":
        conflicts.landing_conflict(team, entry, [rec], ["a.py", "b.py"], "w", [], ports=ports)
    elif removal == "review":
        verdicts.send_review_back(team, {"wo": "w", "zone": "Z"}, [{"id": "F-1", "where": "a.py:1", "what": "x"}],
                                  "Kong", ports=ports)
    else:
        entries.prune_queue(team, ports=ports)
        assert team.notify.call_args.args[:2] == ("Orc-Dan2x", "NOTE")
    assert not shared_files.exists(entry)
    team.log.assert_called_once_with(expected)


@pytest.mark.parametrize("lab, causes, landed, present, absent", [
    pytest.param(True, ["cause"], None, ("conflicts with cause, in its integration run, not landed",
                                          "until it lands or bounces", "merge main (wo-pull w)"),
                 ("on main", "already", "merge main now", "--landing"), id="lab-in-run"),
    pytest.param(True, ["older"], {"hash": "X", "wos": ["older"], "range": "B..X"},
                 ("A/value", "older", "on main already", "merge main now (wo-pull w)"),
                 ("until it lands", "--landing"), id="lab-on-main"),
    pytest.param(False, ["cause"], None,
                 ("conflicts with cause, in its integration run, not landed", "until it lands or bounces",
                  "merge landing (wo-pull w --landing)"),
                 ("not merge landing", "promoted", "merge landing now", "already"), id="team-in-run"),
    pytest.param(False, ["older"], {"hash": "X", "wos": ["older"], "range": "B..X"},
                 ("A/value", "older", "on landing already", "merge it now (wo-pull w --landing)"),
                 ("not merge landing", "promoted", "until it lands"), id="team-on-landing"),
    pytest.param(False, [], None,
                 ("conflict in A/value; no landed work order that changed these files is recorded: "
                  "merge landing now (wo-pull w --landing)",), ("already",), id="team-none-recorded"),
    pytest.param(True, [], None,
                 ("no landed work order that changed these files is recorded: merge main now (wo-pull w)",),
                 ("already", "--landing"), id="lab-none-recorded"),
])
def test_conflict_notice_and_bounce_file(shared_files, lab, causes, landed, present, absent):
    team, ports = review_case(shared_files)
    team.lab = lab
    if lab:
        team.integration = team.landing = "main"
    rec = {"wo": "w", "zone": "A", "queued": "now"}
    path = team.dir / "queue/w.json"
    shared_files.write_text(path, "{}")
    if landed:
        shared_files.write_text(team.dir / "landed.log", json.dumps(landed) + "\n")
    assert conflicts.landing_conflict(team, path, [rec], ["A/value"], "w", causes, ports=ports) == 2
    text = team.notify.call_args.args[-1].lower()
    assert all(s.lower() in text for s in present) and not any(s.lower() in text for s in absent)
    assert not shared_files.exists(path)
    assert shared_files.read_text(team.dir / "wo/w.bounce.txt") == "A/value\n"
    assert "queued" not in team.wo("w")


@pytest.mark.parametrize("fail", [True, False])
def test_retirement_commits_complete_record_before_removing_original(shared_files, monkeypatch, fail):
    team, ports = review_case(shared_files)
    rec = dict(wo="w", zone="A", tree="/gone", branch="wo/A/w")
    team.save_wo(rec)
    monkeypatch.setattr(commands, "git", Mock(return_value=SimpleNamespace(stdout="tip")))
    args = SimpleNamespace(wo="w", force=False, reason="done")
    retired = team.wo_file("w").with_suffix(".retired.json")
    if fail:
        monkeypatch.setattr(shared_files, "write_atomic", Mock(side_effect=OSError("full")))
        with pytest.raises(OSError, match="full"):
            commands.cmd_wo_retire(team, args, ports=ports)
        assert team.wo("w") == rec and not shared_files.exists(retired)
    else:
        commands.cmd_wo_retire(team, args, ports=ports)
        saved = json.loads(shared_files.read_text(retired))
        assert rec.items() <= saved.items() and saved["retired_reason"] == "done"
        assert not shared_files.exists(team.wo_file("w"))


@pytest.mark.parametrize("queued", [True, False])
def test_retire_keeps_queued_or_untracked_work(shared_files, monkeypatch, queued, capsys):
    team, ports = review_case(shared_files)
    shared_files.ensure_folder(team.repo)
    shared_files.write_text(team.repo / ".git", "gitdir: work")
    shared_files.write_text(team.repo / "new_work.py", "work")
    rec = dict(wo="w", zone="A", tree=str(team.repo))
    team.save_wo(rec)
    if queued:
        ports.save_record(team.dir / "queue/first.json", {"wos": ["w"]})
    status = Mock(return_value="?? new_work.py")
    monkeypatch.setattr(commands, "out", status)
    monkeypatch.setattr(commands, "security_findings", Mock(return_value=[]))
    with pytest.raises(SystemExit):
        commands.cmd_wo_retire(team, SimpleNamespace(wo="w", force=False), ports=ports)
    assert ("land-cancel" if queued else "new_work.py") in capsys.readouterr().err
    assert team.wo("w") == rec and shared_files.read_text(team.repo / "new_work.py") == "work"
    if queued:
        status.assert_not_called()
    else:
        status.assert_called_once_with(ports, team.repo, "status", "--porcelain", "--untracked-files=normal")


def test_landed_entry_is_removed_and_unknown_order_is_set_aside(shared_files, capsys):
    team, ports = review_case(shared_files)
    ports.save_record(team.dir / "wo/gone.landed.json", {"wo": "gone"})
    for name in ("gone", "ghost"):
        ports.save_record(team.dir / f"queue/{name}.json", {"wos": [name]})
    entries.prune_queue(team, ports=ports)
    assert entries.entries(team, ports=ports) == []
    assert shared_files.list_folder(team.dir / "queue-stale") == ["ghost.json"]
    assert "no record (ghost)" in team.notify.call_args.args[2]
    with pytest.raises(SystemExit) as refusal:
        commands.cmd_land_next(team, SimpleNamespace(wo="gone"), ports=ports)
    assert refusal.value.code == 5 and "has landed" in capsys.readouterr().err

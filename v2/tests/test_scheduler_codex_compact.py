# codechi:test zit
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.model.mail import RUNTIME
from dan.paths.env_name import env_name
from dan.testing.scheduler_codex import thread_record_stand_in
from dan.scheduler.constants import COMPACT_COMMAND, RESUME_LINE
from dan.scheduler.queue_refresh import queue_compaction, queue_refresh
from dan.testing import scheduler as loop
from dan.testing.scheduler_codex import seat_harness_stand_in
from loop_support import SCREEN_EMPTY


CODEX = "/opt/codex/bin/codex"


@pytest.mark.parametrize("handoff_case", ["canonical", "legacy", "missing"])
@pytest.mark.parametrize("harness,body,typed,version,location,expected_body,cfg", [
    pytest.param("codex", COMPACT_COMMAND, "/compact", None, None, None, None, id="codex-compact-command"),
    pytest.param("codex", "/compact", "/compact", None, None, None, None, id="codex-compact-bare"),
    pytest.param("codex", "/clear", "/clear", None, None, None, None, id="codex-clear"),
    pytest.param("codex", "/help me", None, None, None, "/help me", None, id="codex-help-unchanged"),
    pytest.param("codex", "/tmp/x is full", None, None, None, "/tmp/x is full", None, id="codex-path-unchanged"),
    pytest.param("codex", "/compactor is full", None, None, None, "/compactor is full", None, id="codex-compactor-unchanged"),
    pytest.param("codex", "/helpme", None, None, None, "/helpme", None, id="codex-helpme-unchanged"),
    pytest.param("codex", RESUME_LINE, None, "0.0.1", None, None, None, id="codex-resume"),
    pytest.param("codex", "/recover-from-compact", None, "0.0.1", None, None, None, id="codex-recover"),
    pytest.param("codex", RESUME_LINE, None, "0.0.10", None, None, None, id="codex-latest-version"),
    pytest.param("claude_code", COMPACT_COMMAND, None, None, None, None, None, id="claude-compact"),
    pytest.param("claude_code", RESUME_LINE, None, None, None, None, None, id="claude-resume"),
    pytest.param("claude_code", "/recover-from-compact", None, None, None, None, None, id="claude-recover"),
    pytest.param("codex", "/refocus", None, None, "commands/refocus.md",
                 "Do the steps of {root}/commands/refocus.md.", None, id="codex-refocus-command"),
    pytest.param("codex", "/refocus", None, None, "commands/refocus.md",
                 "Do the steps of {root}/commands/refocus.md.", {"refresh_commands": ["/prepare-for-compact"]},
                 id="codex-refocus-team-list-omits"),
    pytest.param("codex", "/team-only", None, None, "commands/team-only.md",
                 "Do the steps of {root}/commands/team-only.md.", {"refresh_commands": ["/team-only"]},
                 id="codex-team-only-command"),
    pytest.param("codex", "/refocus", None, None, "skills/refocus/SKILL.md",
                 "Do the steps of {root}/skills/refocus/SKILL.md.", None, id="codex-refocus-skill"),
    pytest.param("codex", "/prepare-for-compact", None, None, "commands/prepare-for-compact.md",
                 "Do the steps of {root}/commands/prepare-for-compact.md.", None, id="codex-prepare-for-compact"),
    pytest.param("codex", "/start-clean seat-key-1", None, None, "commands/start-clean.md",
                 "Do the steps of {root}/commands/start-clean.md, with $ARGUMENTS as seat-key-1.", None, id="codex-start-clean"),
    pytest.param("codex", "/seat-resume seat-key-1", None, None, "commands/seat-resume.md",
                 "Do the steps of {root}/commands/seat-resume.md, with $ARGUMENTS as seat-key-1.", None, id="codex-seat-resume"),
    pytest.param("claude_code", "/refocus", None, None, None, None, None, id="claude-refocus"),
    pytest.param("claude_code", "/start-clean seat-key-1", None, None, None, None, None, id="claude-start-clean"),
    pytest.param("claude_code", "/seat-resume seat-key-1", None, None, None, None, None, id="claude-seat-resume"),
    pytest.param("claude_code", "/prepare-for-compact", None, None, None, None, None, id="claude-prepare-for-compact"),
])
def test_deliver_compaction(compact_scenario, harness, body, typed, version, location, expected_body, cfg, handoff_case):
    team, herdr, store, rt, root, calls = compact_scenario
    seat_dir = root / "actual-seat"
    canonical = seat_dir / "ledger/reports/handoff.md"
    legacy = seat_dir / "ledger/handoff.md"
    team.team_json = lambda: {"lanes": {}}
    team.ports.seats.launch_target = lambda _team, key: SimpleNamespace(session_dir=seat_dir)
    if handoff_case in ("canonical", "legacy"):
        loop.write(legacy, "old handoff")
    if handoff_case == "canonical":
        loop.write(canonical, "current handoff")
    swt = root / "seat/worktree"
    rt.files.ensure_folder(swt.parent / "ledger")
    rt.files.write_text(swt.parent / "ledger/ctx-state.thread.json", thread_record_stand_in("T"))
    rt.files.append(team.dir / "launch/a.sh", f"export {env_name('CODETEAM_SWT')}={swt}\n")
    if cfg is not None:
        team.cfg.update(cfg)
    rt.seat_harness = seat_harness_stand_in({"a": harness})
    if version == "0.0.10":
        rt.files.ensure_folder(root.parent / "0.0.9")
        rt.files.ensure_folder(root.parent / "0.0.10")
    if location:
        rt.files.ensure_folder((root / location).parent)
        rt.files.write_text(root / location, "command contents")
    mid = store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", body)
    rt.deliver(team.session("a"), mid, team.state)
    assert store.get(mid)["state"] == "delivered"
    assert store.get(mid)["body"] == body
    is_resume = body == RESUME_LINE
    if harness == "claude_code":
        if is_resume:
            assert len(herdr.prompts) == 1
            assert herdr.prompts[0][0] == "a"
            delivered = herdr.prompts[0][1]
            assert ".claude/commands/recover-from-compact.md" in delivered
        else:
            assert herdr.prompts == [("a", body)]
        assert herdr.typed == []
        assert herdr.keys == []
        assert calls == []
    elif typed is not None:
        assert herdr.prompts == []
        assert herdr.typed == [("a", typed)]
        assert herdr.keys == [("p-a", "enter")]
        assert herdr.key_times[0] - herdr.typing_times[0] >= 1
        assert calls == []
    else:
        assert len(calls) == 1
        assert calls[0][:-1] == [CODEX, "queue", "--thread", "T", "--message"]
        if expected_body:
            assert calls[0][-1] == expected_body.format(root=root)
        else:
            delivered = calls[0][-1]
            assert str(root.parent / version / "commands/recover-from-compact.md") in delivered
            if body == "/recover-from-compact":
                assert str(canonical) not in delivered
                assert str(legacy) not in delivered
        assert ".claude" not in calls[0][-1]
        assert herdr.prompts == []
        assert herdr.typed == []
        assert herdr.keys == []
    if is_resume:
        assert f"next handoff to {canonical}" in delivered
        if handoff_case == "missing":
            assert delivered.count(str(canonical)) == 1
            assert str(legacy) not in delivered
        else:
            selected = canonical if handoff_case == "canonical" else legacy
            assert f"earlier handoff is {selected}" in delivered


def test_deliver_reads_launch_once(compact_scenario, monkeypatch):
    team, _, store, rt, root, _ = compact_scenario
    team.team_json = lambda: {"lanes": {}}
    team.ports.seats.launch_target = lambda _team, key: SimpleNamespace(session_dir=root / "actual-seat")
    swt = root / "seat/worktree"
    rt.files.ensure_folder(swt.parent / "ledger")
    rt.files.write_text(swt.parent / "ledger/ctx-state.thread.json", thread_record_stand_in("T"))
    rt.files.append(team.dir / "launch/a.sh", f"export {env_name('CODETEAM_SWT')}={swt}\n")
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    read_text = Mock(wraps=rt.files.read_text)
    monkeypatch.setattr(rt.files, "read_text", read_text)
    mid = store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", RESUME_LINE)
    rt.deliver(team.session("a"), mid, team.state)
    assert store.get(mid)["state"] == "delivered"
    assert sum(call.args[0] == team.dir / "launch" / "a.sh" for call in read_text.call_args_list) == 1


def test_queue_compaction_delivery(compact_scenario):
    team, herdr, store, rt, root, calls = compact_scenario
    team.team_json = lambda: {"lanes": {}}
    team.ports.seats.launch_target = lambda _team, key: SimpleNamespace(session_dir=root / "actual-seat")
    handoff = root / "actual-seat/ledger/reports/handoff.md"
    loop.write(handoff, "previous handoff")
    swt = root / "seat/worktree"
    rt.files.ensure_folder(swt.parent / "ledger")
    rt.files.write_text(swt.parent / "ledger/ctx-state.thread.json", thread_record_stand_in("T"))
    rt.files.append(team.dir / "launch/a.sh", f"export {env_name('CODETEAM_SWT')}={swt}\n")
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    mids = queue_compaction(store, team.session("a"), loop.clock.now())["refresh_mids"]
    assert len(mids) == 2
    rt.deliver(team.session("a"), mids[0], team.state)
    assert herdr.typed == [("a", "/compact")]
    assert herdr.keys == [("p-a", "enter")]
    assert calls == []
    assert store.get(mids[0])["state"] == "delivered"
    herdr.screen = SCREEN_EMPTY
    rt.deliver(team.session("a"), mids[1], team.state)
    assert len(calls) == 1
    assert calls[0][:-1] == [CODEX, "queue", "--thread", "T", "--message"]
    assert str(root / "commands/recover-from-compact.md") in calls[0][-1]
    assert f"earlier handoff is {handoff}" in calls[0][-1]
    assert f"next handoff to {handoff}" in calls[0][-1]
    assert herdr.typed == [("a", "/compact")]
    assert [store.get(mid)["body"] for mid in mids] == [COMPACT_COMMAND, RESUME_LINE]
    assert store.get(mids[1])["state"] == "delivered"


@pytest.mark.parametrize("harness,location,expected", [
    pytest.param("codex", "commands/refocus.md", True, id="codex-command"),
    pytest.param("codex", "skills/refocus/SKILL.md", True, id="codex-skill"),
    pytest.param("codex", ".claude/commands/refocus.md", False, id="codex-claude-only"),
    pytest.param("claude_code", ".claude/commands/refocus.md", True, id="claude-command"),
])
def test_queue_refresh(compact_scenario, harness, location, expected):
    team, _, store, rt, root, _ = compact_scenario
    rt.seat_harness = seat_harness_stand_in({"a": harness})
    path = (team.session("a").cwd if location.startswith(".claude/") else root) / location
    rt.files.ensure_folder(path.parent)
    rt.files.write_text(path, "refocus")
    result = queue_refresh(rt, team.session("a"), team.state, ("/refocus",), loop.clock.now(), 42, "refresh")
    assert result is expected
    pending = store.pending("a")
    if expected:
        assert [message["body"] for message in pending] == ["/refocus"]
    else:
        assert pending == []
        assert any("refresh not queued; missing command(s): /refocus" in call.args[0]
                   for call in rt.log.call_args_list)

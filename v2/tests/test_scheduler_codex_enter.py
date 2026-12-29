# codechi:test zit
import json
from functools import partial
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from shlex import quote
from unittest.mock import Mock

import pytest

from dan.failures.parse_fault_line import parse_fault_line
from dan.model.errors import FileError, HerdrError
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.testing.scheduler_codex import seat_harness_stand_in, thread_record_stand_in
from loop_support import SCREEN_EMPTY


FIXTURES = Path(__file__).parent / "fixtures" / "codex" / "panes"
CODEX = "/opt/codex/bin/codex"


@pytest.mark.parametrize("failure,code", [
    pytest.param("type", "agent_blocked", id="typing-refused"),
    pytest.param("enter", "agent_not_ready", id="enter-refused"),
])
def test_deliver_codex_first_pane_refusal_holds_batch(scenario, failure, code):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.log = Mock()
    if failure == "type":
        herdr.agent_type = Mock(side_effect=HerdrError(code))
    else:
        herdr.agent_send_keys = Mock(side_effect=HerdrError(code))
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First record")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Second record")
    rt.deliver(team.session("a"), (first, second), team.state)
    assert [(store.get(mid)["state"], store.get(mid)["note"]) for mid in (first, second)] == [
        ("held", code), ("held", code)
    ]
    assert rt.log.call_count == 1
    assert code in rt.log.call_args.args[0]
    assert not rt.ports.proc.processes
    if failure == "type":
        assert herdr.keys == []
        assert herdr.typed == []
        assert not team.state["a"].get("first_mail_typed")
    else:
        assert len(herdr.typed) == 1
        assert herdr.typed[0][0] == "a"
        assert "First record" in herdr.typed[0][1]
        assert "Second record" not in herdr.typed[0][1]
        assert team.state["a"]["first_mail_typed"] == first
        herdr.agent_send_keys.assert_called_once_with("p-a", "enter", by_pane=True)
        herdr.screen = SCREEN_EMPTY
        rt.deliver(team.session("a"), (first, second), team.state)
        assert len(herdr.typed) == 1
        herdr.agent_send_keys.assert_called_once_with("p-a", "enter", by_pane=True)
        assert [store.get(mid)["state"] for mid in (first, second)] == ["held", "held"]
        assert rt.log.call_count == 1
        lines = rt.files.read_text(fault_log_path(rt.ports.child_env()["HOME"])).splitlines()
        assert len(lines) == 1
        fault = parse_fault_line(lines[0])
        assert fault is not None
        assert (fault.reason, fault.tool, fault.folder) == ("codex-enter-failed", "codeteam2", str(team.session("a").cwd))


@pytest.mark.parametrize("release", [
    pytest.param("held", id="still-held"),
    pytest.param("released", id="released-on-status-change"),
    pytest.param("unreadable", id="released-unreadable-screen"),
])
def test_deliver_codex_failed_enter_recovers_own_composer(scenario, tmp_path, release):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.seen.add("a")
    team.state["a"]["status"] = "idle"
    send_keys = herdr.agent_send_keys
    herdr.agent_send_keys = Mock(side_effect=HerdrError("agent_not_ready"))
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First record to recover")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Second record must wait")
    rt.deliver(team.session("a"), (first, second), team.state)
    assert [store.get(mid)["state"] for mid in (first, second)] == ["held", "held"]
    assert len(herdr.typed) == 1
    typed = herdr.typed[0][1]
    assert "First record to recover" in typed and "Second record must wait" not in typed
    herdr.screen = (FIXTURES / "typed-enter-swallowed.txt").read_text().replace(
        "Run the shell command `sleep 10; cat calc.py` and then tell me in one line what calc.py does.",
        " ".join(typed.split()),
    )
    swt = tmp_path / "seat" / "worktree"
    rt.files.ensure_folder(team.dir / "launch")
    rt.files.write(team.dir / "launch" / "a.sh", f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n")
    rt.files.ensure_folder(swt.parent / "ledger")
    rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in("T"))
    calls = []

    def program(request):
        calls.append(list(request.argv))
        return 0, Result(1, stderr=b"queue failed")

    rt.ports.proc.programs[CODEX] = program
    if release != "held":
        screen = herdr.screen
        if release == "unreadable":
            herdr.screen = None
        herdr.status["a"] = "working"
        rt.tick()
        assert [store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
        rt.deliver(team.session("a"), (first, second), team.state)
        assert herdr.typed == [("a", typed)]
        assert calls == []
        assert [store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
        herdr.screen = screen
    third = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Later mail must wait")
    herdr.agent_send_keys = send_keys
    rt.deliver(team.session("a"), (first, second, third), team.state)
    assert herdr.keys == [("a", "enter")]
    assert herdr.typed == [("a", typed)]
    assert calls == []
    assert [store.get(mid)["state"] for mid in (first, second, third)] == [
        "delivered", "held" if release == "held" else "queued", "queued"
    ]
    assert store.get(first)["delivered_at"] is not None


def test_tick_codex_failed_enter_recovers_without_queued_mail(scenario):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.seen.add("a")
    team.state["a"]["status"] = "idle"
    send_keys = herdr.agent_send_keys
    herdr.agent_send_keys = Mock(side_effect=HerdrError("agent_not_ready"))
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First record to recover")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Second record must wait")
    rt.deliver(team.session("a"), (first, second), team.state)
    assert [store.get(mid)["state"] for mid in (first, second)] == ["held", "held"]
    typed = herdr.typed[0][1]
    herdr.screen = (FIXTURES / "typed-enter-swallowed.txt").read_text().replace(
        "Run the shell command `sleep 10; cat calc.py` and then tell me in one line what calc.py does.",
        " ".join(typed.split()),
    )
    herdr.agent_send_keys = send_keys
    rt.tick()
    assert herdr.keys == [("a", "enter")]
    assert herdr.typed == [("a", typed)]
    assert [store.get(mid)["state"] for mid in (first, second)] == ["delivered", "held"]
    assert store.get(first)["delivered_at"] is not None


@pytest.mark.parametrize("evidence", [
    pytest.param("thread", id="new-thread"),
    pytest.param("rollout", id="rollout-user-message"),
    pytest.param("none", id="no-evidence-retypes"),
    pytest.param("delayed-rollout", id="rollout-before-retry"),
    pytest.param("other-rollout", id="threadless-other-seat-rollout"),
    pytest.param("recorded-other-rollout", id="recorded-thread-other-seat-rollout"),
    pytest.param("restart-unmatched", id="restart-rollout-without-mail"),
    pytest.param("partial-thread", id="half-written-thread-record-other-rollout"),
    pytest.param("unreadable-thread", id="unreadable-thread-record"),
    pytest.param("stale-thread", id="stale-thread-record"),
    pytest.param("stale-rollout", id="stale-user-message-in-fresh-rollout"),
    pytest.param("delivered-other", id="intentionally-redeliver-other-mail"),
])
def test_deliver_codex_failed_enter_empty_composer(scenario, tmp_path, evidence):
    team, herdr, store, rt = scenario
    rt.seat_harness = seat_harness_stand_in({"a": "codex"})
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.seen.add("a")
    team.state["a"]["status"] = "idle"
    thread = "01a2a4b0-a168-7641-93fe-78e8b4a3e35d"
    team.state["a"]["sid"] = thread
    swt = tmp_path / "seat" / "worktree"
    home = tmp_path / "codex-home"
    rt.ports = replace(rt.ports, child_env=partial(dict, HOME=str(tmp_path / "home"), CODEX_HOME=str(home)))
    rt.files.ensure_folder(team.dir / "launch")
    rt.files.write(team.dir / "launch" / "a.sh", f"export {env_name('CODETEAM_SWT')}={quote(str(swt))}\n"
                   f"export CODEX_HOME={quote(str(home))}\n")
    if evidence in ("rollout", "delayed-rollout", "stale-thread", "stale-rollout",
                    "recorded-other-rollout", "restart-unmatched", "partial-thread", "unreadable-thread"):
        rt.files.ensure_folder(swt.parent / "ledger")
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in(thread))
        rt.clock.sleep(1)
        rt.ports.proc.programs[CODEX] = lambda request: (0, Result(1, stderr=b"queue failed"))
    send_keys = herdr.agent_send_keys
    herdr.agent_send_keys = Mock(side_effect=HerdrError("agent_not_ready"))
    first = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "First record to recover")
    second = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Second record must wait")
    single_offer = evidence in ("recorded-other-rollout", "restart-unmatched", "partial-thread", "unreadable-thread")
    rt.deliver(team.session("a"), (first,) if single_offer else (first, second), team.state)
    assert [store.get(mid)["state"] for mid in (first, second)] == [
        "held", "queued" if single_offer else "held"
    ]
    typed = herdr.typed[0][1]
    held_cases = ("none", "recorded-other-rollout", "restart-unmatched", "partial-thread", "unreadable-thread")
    if evidence not in held_cases:
        herdr.screen = None
        herdr.status["a"] = "working"
        rt.tick()
        assert [store.get(mid)["state"] for mid in (first, second)] == ["queued", "queued"]
        assert herdr.typed == [("a", typed)]
    herdr.agent_send_keys = send_keys
    herdr.screen = (FIXTURES / "idle-startup.txt").read_text()
    rt.clock.sleep(1)
    if evidence in ("thread", "delivered-other"):
        rt.files.ensure_folder(swt.parent / "ledger")
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in(thread))
    other_thread = "01a2a4b0-a168-7641-93fe-78e8b4a3e999"
    if evidence == "restart-unmatched":
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", thread_record_stand_in(other_thread))
    if evidence == "partial-thread":
        rt.files.write(swt.parent / "ledger" / "ctx-state.thread.json", '{"thread_id":')
    read_errors = []
    if evidence == "unreadable-thread":
        files = rt.files
        thread_path = swt.parent / "ledger" / "ctx-state.thread.json"

        def read_text(path, **kwargs):
            if Path(path) == thread_path:
                read_errors.append(path)
                raise FileError(13, "Permission denied", str(path))
            return files.read_text(path, **kwargs)

        rt.files = Mock(wraps=files)
        rt.files.read_text.side_effect = read_text
        rt.ports = replace(rt.ports, files=rt.files)
    if evidence == "delayed-rollout":
        rt.screen_hold(team.session("a"), team.state)
        assert store.get(first)["state"] == "queued"
        assert herdr.typed == [("a", typed)]
    if evidence in ("thread", "delivered-other", "rollout", "delayed-rollout", "other-rollout",
                    "recorded-other-rollout", "restart-unmatched", "stale-rollout", "partial-thread"):
        folder = home / "sessions" / "2027" / "01" / "15"
        rt.files.ensure_folder(folder)
        timestamp = rt.clock.now() - (10 if evidence == "stale-rollout" else 0)
        record = {"timestamp": datetime.fromtimestamp(timestamp, timezone.utc).isoformat(), "type": "response_item",
                  "payload": {"type": "message", "role": "user",
                              "content": [{"type": "input_text", "text":
                                           "Unrelated message" if evidence == "restart-unmatched" else typed}]}}
        rollout_thread = other_thread if evidence in ("other-rollout", "recorded-other-rollout",
                                                      "restart-unmatched", "partial-thread") else thread
        rt.files.write(folder / f"rollout-2027-01-15T08-00-01-{rollout_thread}.jsonl", json.dumps(record) + "\n")
    retypes = evidence in (*held_cases, "other-rollout", "stale-thread", "stale-rollout")
    if retypes:
        rt.screen_hold(team.session("a"), team.state)
        assert [store.get(mid)["state"] for mid in (first, second)] == [
            "queued", "held" if evidence == "none" else "queued"
        ]
        assert not team.state["a"].get("enter_pending")
        if evidence == "unreadable-thread":
            assert read_errors
    rt.deliver(team.session("a"), (first,), team.state)
    if retypes:
        assert len(herdr.typed) == 2
        assert "First record to recover" in herdr.typed[1][1]
        assert herdr.keys == [("p-a", "enter")]
    else:
        assert herdr.typed == [("a", typed)]
        assert herdr.keys == []
        if evidence == "delivered-other":
            other = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "Intentionally offered again")
            store.mark(other, "delivered")
            rt.ports.proc.programs[CODEX] = lambda request: (0, Result(1, stderr=b"queue failed"))
            rt.deliver(team.session("a"), (other,), team.state)
            assert len(herdr.typed) == 2
            assert "Intentionally offered again" in herdr.typed[1][1]
            assert herdr.keys == [("p-a", "enter")]
    assert [store.get(mid)["state"] for mid in (first, second)] == [
        "delivered", "held" if evidence == "none" else "delivered" if evidence in ("rollout", "delayed-rollout")
        else "queued"
    ]
    assert store.get(first)["delivered_at"] is not None

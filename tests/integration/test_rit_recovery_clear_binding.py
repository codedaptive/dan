# codechi:test rit
import json
import re
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import pytest
from dan.adapters.mailstore import SqliteMailStore
from dan.fakes.panes import FakePanes
from dan.team.team_launch_history import LaunchHistory
from dan.team.team_recovery_session import recovery_session
from dan.transcripts.turn_evidence import turn_evidence
from recovery_helpers.cold_start_case import cold_start_case
from recovery_helpers.recovery_reader_case import recovery_reader_case
from recovery_helpers.recovery_start_turn import recovery_start_turn
from test_rit_recovery_launch_binding import _session_start
@pytest.mark.parametrize("cold_start_case", [
    pytest.param({"backend": "files", "harness": "claude", "model": "claude-opus-5-5"}, id="files"),
], indirect=True)
def test_rit_claude_session_recovery_session_runtime_clear_binding(
    recovery_reader_case: SimpleNamespace, cold_start_case: SimpleNamespace,
) -> None:
    current = recovery_reader_case.prepare("unfinished")
    case, startup = cold_start_case.first, current.rollout
    rt, key, history = current.rt, current.key, current.history
    team, clock = rt.team, rt.clock
    assert isinstance(rt.store, SqliteMailStore)
    before = {current.mid: rt.store.get(current.mid)["attempts"]}
    assert (rt.store.get(current.mid)["state"], before[current.mid]) == ("held", 1)
    seat = team.session(key)
    assert seat is not None and seat.harness == "claude"
    start_id, address = current.rec["start_id"], current.rec["address"]
    identity = (Path(team.manifest).stem, key, start_id)
    original, original_bytes = history.current(*identity), history.path.read_bytes()
    startup.write_bytes(recovery_start_turn(current.launch.prompt, current.started_at, "unfinished"))
    sends = []
    rt.transport = SimpleNamespace(deliver=lambda agent, text: sends.append((agent, text)) or True)
    rt.herdr, queue = FakePanes(clock), SimpleNamespace(docs_next=lambda root: None, docs_review_on=lambda manifest: False)
    rt.ports = replace(rt.ports, panes=rt.herdr, docs_queue=lambda: queue, resume_turn=lambda: None)
    team.disk_check_s = team.patrol_min = team.idle_exit_min = team.gather_s = 0
    team.cfg["refresh_idle_min"] = 0
    team.save_state({key: current.rec})
    def tick(status: str | None = None) -> dict:
        clock.sleep(1)
        if status is not None:
            rt.terminals.report(address, status)
        rt.tick()
        return team.load_state()[key]
    def clear(conversation: str, transcript: Path) -> None:
        _session_start(case, start_id, conversation, "clear", transcript_path=transcript, harness="claude")
        record = json.loads((history.seat_home / ".session.json").read_text())
        assert record == {"start_id": start_id, "session_id": conversation,
                          "transcript_path": str(transcript), "source": "clear"}
        assert recovery_session(rt.files, history.seat_home, harness="claude", team=identity[0], seat=key,
                                start_id=start_id, source="clear") == (conversation, str(transcript))
    def delivery(index: int, mid: int, conversation: str, transcript: Path) -> str:
        row = rt.store.get(mid)
        assert (row["state"], row["attempts"]) == ("delivered", before[mid] + 1)
        assert row["body"] in sends[index][1]
        match = re.search(r"\[delivery ([^\]\s]+)\]", sends[index][1])
        assert match is not None
        token = match.group(1)
        state = team.load_state()
        assert LaunchHistory.settle(rt.files, current.logs.append, key, state[key])
        team.save_state(state)
        rows = [json.loads(line) for line in history.path.read_bytes().splitlines()]
        bound = [item for item in rows if item.get("delivery_id") == token]
        assert len(bound) == 1
        assert (bound[0]["conversation_id"], bound[0]["transcript_path"]) == (conversation, str(transcript))
        return token
    def uncompleted(token: str, conversation: str, transcript: Path) -> None:
        sent = history.delivery(*identity, token)
        assert (sent["conversation_id"], sent["transcript_path"]) == (conversation, str(transcript))
        assert turn_evidence(Path(sent["transcript_path"]).read_bytes(), delivery_id=token).status == "none"
    rec = tick("working")
    assert not sends
    assert rec["recovery_pending"] and rt.store.get(current.mid)["attempts"] == before[current.mid]
    a_turn_at = current.started_at + 2
    clock.sleep(10)
    clear_a, clear_b = (history.seat_home / name for name in ("clear-a.jsonl", "clear-b.jsonl"))
    clear_a.write_bytes(recovery_start_turn(current.launch.prompt, a_turn_at))
    assert turn_evidence(clear_a.read_bytes(), delivery_id=current.rec["delivery_id"]).status == "completed"
    clear("clear-a", clear_a)
    rec = tick("idle")
    assert history.current(*identity) == original
    assert history.path.read_bytes().startswith(original_bytes)
    binding_a = history.latest_binding(*identity)
    assert (binding_a["kind"], binding_a["conversation_id"], binding_a["transcript_path"]) == (
        "clear", "clear-a", str(clear_a))
    assert rec.get("no_turn") and "recovery" not in rec["no_turn"]
    assert not rec.get("recovery_pending")
    assert rec["last_completed_turn_started_at"] == a_turn_at
    uncompleted(current.rec["delivery_id"], current.launch.sid, startup)
    assert len([line for line in current.logs if line.startswith("fault:")]) == 1
    assert not sends
    waiting = rt.store.get(current.mid)
    assert waiting["state"] in ("held", "queued") and waiting["attempts"] == before[current.mid]
    unchanged, episode = history.path.read_bytes(), rec["no_turn"].copy()
    clear("clear-a", clear_a)
    assert tick()["no_turn"] == episode
    assert not sends
    assert history.path.read_bytes() == unchanged
    assert len([line for line in current.logs if line.startswith("fault:")]) == 1
    assert rt.store.get(current.mid)["attempts"] == before[current.mid]
    assert "no_turn" not in tick("working")
    assert not sends
    assert rt.store.get(current.mid)["attempts"] == before[current.mid]
    tick("idle")
    assert len(sends) == 1
    first_id = delivery(0, current.mid, "clear-a", clear_a)
    assert first_id != current.rec["delivery_id"]
    assert current.launch.prompt not in sends[0][1]
    rec = tick("working")
    b_turn_at = current.started_at + 20
    clock.sleep(10)
    clear_b.write_bytes(recovery_start_turn(sends[0][1], b_turn_at))
    assert turn_evidence(clear_b.read_bytes(), delivery_id=first_id).status == "completed"
    clear("clear-b", clear_b)
    rec = tick("idle")
    binding_b = history.latest_binding(*identity)
    assert binding_b["conversation_id"] == "clear-b" and binding_b["transcript_path"] == str(clear_b)
    assert history.current(*identity) == original and rec.get("no_turn")
    assert rec["last_completed_turn_started_at"] == b_turn_at
    uncompleted(first_id, "clear-a", clear_a)
    assert len(sends) == 1
    assert (rt.store.get(current.mid)["state"], rt.store.get(current.mid)["attempts"]) == ("delivered", before[current.mid] + 1)
    assert len([line for line in current.logs if line.startswith("fault:")]) == 2
    unchanged, episode = history.path.read_bytes(), rec["no_turn"].copy()
    later = rt.store.add("general", "Orc", "NOTE", seat.display, key, "ordinary mail after second clear")
    before[later] = rt.store.get(later)["attempts"]
    assert (rt.store.get(later)["state"], before[later]) == ("queued", 0)
    for conversation, transcript in (("clear-b", clear_b), ("clear-a", clear_a)):
        clear(conversation, transcript)
        assert tick()["no_turn"] == episode
        assert len(sends) == 1
        assert history.path.read_bytes() == unchanged
        assert history.latest_binding(*identity) == binding_b
        assert (rt.store.get(later)["state"], rt.store.get(later)["attempts"]) == ("queued", before[later])
        assert rt.store.get(current.mid)["attempts"] == before[current.mid] + 1
        assert len([line for line in current.logs if line.startswith("fault:")]) == 2
    assert "no_turn" not in tick("working")
    assert len(sends) == 1
    assert rt.store.get(later)["attempts"] == before[later]
    tick("idle")
    assert len(sends) == 2
    later_id = delivery(1, later, "clear-b", clear_b)
    assert later_id not in (first_id, current.rec["delivery_id"])
    assert rt.store.get(current.mid)["attempts"] == before[current.mid] + 1
    assert history.current(*identity) == original
    assert len([line for line in current.logs if line.startswith("fault:")]) == 2

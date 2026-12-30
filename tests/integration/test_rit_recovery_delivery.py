# codechi:test rit
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.scheduler.constants import RESUME_LINE
from dan.scheduler.recovery_no_turn import recovery_no_turn
from dan.scheduler.recovery_turn import compaction_recovery
from dan.team.team_launch_history import LaunchHistory
from dan.transcripts.turn_evidence import turn_evidence

from recovery_helpers.cold_start_case import cold_start_case
from recovery_helpers.recovery_delivery_case import recovery_delivery_case


def _codex_turn(text: str, at: float, outcome: str = "task_complete") -> bytes:
    rows: list[dict[str, object]] = [
        {"type": "event_msg", "payload": {"type": "task_started"}},
        {"type": "response_item", "payload": {"type": "message", "role": "user",
             "content": [{"type": "input_text", "text": text}]}},
        {"type": "event_msg", "payload": {"type": outcome}},
    ]
    for offset, row in enumerate(rows):
        row["timestamp"] = datetime.fromtimestamp(at + offset / 2, timezone.utc).isoformat()
    return b"".join((json.dumps(row) + "\n").encode() for row in rows)


@pytest.mark.parametrize("cold_start_case", [{"backend": "files", "harness": "codex"}], indirect=True)
@pytest.mark.parametrize("variant,other_fence", [
    pytest.param("intervening", False, id="unrelated-before-submission-held-until-matching-completion"),
    pytest.param("fast", False, id="matching-completed-before-transport-return-releases"),
    pytest.param("missing", False, id="missing-transcript-marker-held-one-fault"),
    pytest.param("duplicate", False, id="duplicate-marker-in-distinct-turns-held-one-fault"),
    pytest.param("aborted", False, id="matching-abort-not-rescued-by-unrelated-completion"),
    pytest.param("fast", True, id="completed-compaction-clears-only-its-own-fence"),
    pytest.param("held", False, id="held-line-not-released-by-matching-transcript"),
    pytest.param("dropped", False, id="dropped-line-not-released-by-matching-transcript"),
])
def test_rit_runtime_deliver_hooks_shared_evidence_compaction_recovery(
    recovery_delivery_case: SimpleNamespace, variant: str, other_fence: bool,
) -> None:
    current = recovery_delivery_case
    rt, rec = current.rt, current.rec
    calls: list[tuple[str, str]] = []
    order: list[str] = []
    base = current.clock.now()

    def submit(thread_id: str, text: str) -> bool:
        calls.append((thread_id, text))
        assert thread_id == "shared-thread"
        if not text.startswith(RESUME_LINE):
            assert "work after recovery" in text
            return True
        order.append("entered")
        prefix, separator, token = text.rpartition(" [delivery ")
        assert separator and prefix == RESUME_LINE and token.endswith("]")
        assert token[:-1].strip() and text.count("[delivery ") == 1
        current.rollout.write_bytes(_codex_turn("unrelated work", base + 1))
        order.extend(("unrelated-completed", "submitted"))
        if variant != "intervening":
            observed = prefix if variant == "missing" else text
            data = _codex_turn(observed, base + 3, "turn_aborted" if variant == "aborted" else "task_complete")
            if variant in ("duplicate", "aborted"):
                data += _codex_turn(text if variant == "duplicate" else "later unrelated work", base + 5)
            with current.rollout.open("ab") as transcript:
                transcript.write(data)
            order.append("turn-ended")
        assert "recovery_compaction" not in rec
        current.clock.sleep(10)
        order.append("returning")
        return True

    current.transport.submit = submit
    rt.deliver(current.seat, [current.mid], current.state)
    expected_order = ["entered", "unrelated-completed", "submitted"]
    assert order == expected_order + ([] if variant == "intervening" else ["turn-ended"]) + ["returning"]
    assert len(calls) == 1
    marker = rec["recovery_compaction"].copy()
    delivery_id = marker["delivery_id"]
    assert calls[0][1] == f"{RESUME_LINE} [delivery {delivery_id}]"
    assert isinstance(delivery_id, str) and delivery_id
    assert LaunchHistory.settle(rt.files, current.logs.append, current.seat.key, rec)
    team_name = Path(rt.team.manifest).stem
    bound = current.history.compaction(team_name, current.seat.key, rec["start_id"], delivery_id)
    assert bound == {"team": team_name, "seat": current.seat.key, "start_id": rec["start_id"],
                     "kind": "compact", "delivery_id": delivery_id, "delivered_at": marker["delivered_at"]}
    saved_history = current.history.path.read_bytes()
    assert saved_history.startswith(current.original_history)
    assert len(saved_history.splitlines()) == 2
    evidence = turn_evidence(current.rollout.read_bytes(), delivery_id=delivery_id)
    assert evidence.status == (
        "completed" if variant in ("fast", "held", "dropped") else "aborted" if variant == "aborted" else "none"
    )
    if variant == "fast":
        assert evidence.turn_started_at is not None
        assert evidence.turn_started_at.timestamp() == base + 3 < rec["delivered_at"]
    if variant in ("held", "dropped"):
        rt.store.mark(current.mid, variant, "recovery line no longer accepted")
        assert rt.store.get(current.mid)["state"] == variant
    rec["awaiting_turn"] = False
    if other_fence:
        recovery_no_turn(rt, current.seat.key, rec, "startup", "startup still unproven", current.clock.now())
        recovery_no_turn(rt, current.seat.key, rec, "compaction", "compaction awaits proof", current.clock.now())
    rt.deliver(current.seat, [current.mail], current.state)
    assert len(calls) == 1 and rt.store.get(current.mail)["state"] == "queued"
    for _ in range(2):
        compaction_recovery(rt, current.seat.key, rec, "idle", current.clock.now())
    if variant == "intervening":
        assert rec["no_turn"]["recovery"] == ["compaction"]
        rt.deliver(current.seat, [current.mail], current.state)
        assert len(calls) == 1 and rt.store.get(current.mail)["attempts"] == 0
        with current.rollout.open("ab") as transcript:
            transcript.write(_codex_turn(calls[0][1], base + 12))
        compaction_recovery(rt, current.seat.key, rec, "idle", current.clock.now() + 20)
    completed = variant in ("fast", "intervening")
    if completed:
        assert "recovery_compaction" not in rec and "refresh_mids" not in rec
        assert rec["last_completed_turn_started_at"] == base + (12 if variant == "intervening" else 3)
        assert rec.get("no_turn", {}).get("recovery") == (["startup"] if other_fence else None)
    else:
        assert rec["recovery_compaction"] == marker
        assert rec["no_turn"]["recovery"] == ["compaction"]
        assert "last_completed_turn_started_at" not in rec
    rt.deliver(current.seat, [current.mail], current.state)
    released = completed and not other_fence
    assert len(calls) == (2 if released else 1)
    mail = rt.store.get(current.mail)
    assert (mail["state"], mail["attempts"], mail["body"]) == (
        "delivered" if released else "queued", int(released), "work after recovery",
    )
    assert len([line for line in current.logs if line.startswith("fault:")]) == int(variant != "fast" or other_fence)
    for _ in range(2):
        compaction_recovery(rt, current.seat.key, rec, "idle", current.clock.now() + 30)
        assert LaunchHistory.settle(rt.files, current.logs.append, current.seat.key, rec)
        assert current.history.path.read_bytes() == saved_history
    assert len(calls) == (2 if released else 1)
    if variant in ("held", "dropped"):
        assert rt.store.get(current.mid)["state"] == variant

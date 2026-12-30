# codechi:test rit
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.scheduler.recovery_turn import recovery_turn

from recovery_helpers.cold_start_case import cold_start_case
from recovery_helpers.recovery_reader_case import recovery_reader_case
from recovery_helpers.recovery_start_turn import recovery_start_turn


@pytest.mark.parametrize("cold_start_case", [
    pytest.param({"backend": "files", "harness": "claude", "model": "claude-opus-5-5"}, id="files"),
], indirect=True)
@pytest.mark.parametrize("transition", ["same-turn-retry", "new-start-id"])
def test_rit_shared_reader_loop_recovery_failure_lifetime(
    recovery_reader_case: SimpleNamespace, transition: str,
) -> None:
    current = recovery_reader_case.prepare("error", kind="seat-resume")
    rt, rec = current.rt, current.rec
    start_id, delivery_id = rec["start_id"], rec["delivery_id"]
    failed = recovery_start_turn(current.launch.prompt, current.started_at, "error")
    current.rollout.write_bytes(failed)
    recovery_turn(rt, current.key, rec, "idle", current.now)
    assert rec["recovery_failed"] == "api_error" and rec["recovery_pending"] is True
    assert rec["no_turn"]["recovery"] == ["startup"]
    held = rt.store.get(current.mid)
    assert held["state"] == "held"
    history = current.history.path.read_bytes()
    logs = tuple(current.logs)
    team = Path(rt.team.manifest).stem
    launch = current.history.current(team, current.key, start_id)
    assert launch is not None and launch["delivery_id"] == delivery_id
    if transition == "same-turn-retry":
        retried = recovery_start_turn(current.launch.prompt, current.started_at, "error-retry")
        assert retried.startswith(failed)
        with current.rollout.open("ab") as transcript:
            transcript.write(retried[len(failed):])
        recovery_turn(rt, current.key, rec, "idle", current.now + 1)
        assert rec.get("recovery_failed") is None and rec["recovery_pending"] is False
        assert rec["start_id"] == start_id and rec["delivery_id"] == delivery_id
        assert rec["last_completed_turn_started_at"] == current.started_at
        assert "no_turn" not in rec
        saved = rt.store.get(current.mid)
        assert (saved["state"], saved["attempts"], saved["body"]) == (
            "queued", held["attempts"], held["body"],
        )
        assert current.history.current(team, current.key, start_id) == launch
    else:
        restarted = recovery_reader_case.restart()
        assert restarted.key == current.key
        assert restarted.rec["start_id"] != start_id and restarted.rec["delivery_id"] != delivery_id
        recovery_turn(rt, current.key, restarted.rec, "idle", restarted.now)
        assert restarted.rec.get("recovery_failed") is None and restarted.rec["recovery_pending"] is True
        assert restarted.rec.get("last_completed_turn_started_at") == current.previous_completed_at
        assert rt.store.get(current.mid) == held
        assert rt.store.get(restarted.mid)["state"] == "held"
        assert launch in current.history.prior(team, current.key, restarted.rec["start_id"])
    assert current.rollout.read_bytes().startswith(failed)
    assert current.history.path.read_bytes().startswith(history)
    assert tuple(current.logs[:len(logs)]) == logs

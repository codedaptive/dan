# codechi:test rit
import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.scheduler.recovery_evidence import recovery_evidence
from dan.scheduler.recovery_turn import recovery_turn

from recovery_helpers.cold_start_case import cold_start_case
from recovery_helpers.recovery_reader_case import recovery_reader_case
from recovery_helpers.recovery_start_turn import recovery_start_turn


@pytest.mark.parametrize("cold_start_case", [
    pytest.param({"backend": "files", "harness": "claude", "model": "claude-opus-5-5"}, id="files"),
], indirect=True)
@pytest.mark.parametrize("case,kind,early,completed,offset", [
    pytest.param("complete", "start", False, True, 0, id="actual-marked-start-release"),
    pytest.param("early", "start", True, True, 0, id="completed-before-record-start-bookkeeping"),
    pytest.param("unrelated-hold", "start", True, True, 0, id="completed-recovery-preserves-unrelated-hold"),
    pytest.param("prior", "resume", False, False, None, id="reused-conversation-prior-delivery-held"),
    pytest.param("resume", "resume", False, True, 0, id="reused-conversation-current-delivery-releases"),
    pytest.param("intervening", "resume", False, True, 2, id="unrelated-turn-before-current-delivery"),
    pytest.param("abort", "start", False, False, None, id="matching-abort-not-rescued"),
    pytest.param("interrupted-retry", "start", False, False, None,
                 id="api-error-successful-retry-interrupt-keeps-recovery-unconfirmed"),
    pytest.param("unfinished", "start", False, False, None, id="matching-unfinished-not-rescued"),
    pytest.param("error", "start", False, False, None, id="matching-api-error-held"),
    pytest.param("complete", "seat-resume", False, True, 0, id="command-args-before-meta-expansion-releases"),
    pytest.param("command-unfinished", "seat-resume", False, False, None, id="captured-command-args-without-completion-held"),
    pytest.param("meta-marker", "seat-resume", False, False, None, id="marker-only-in-meta-expansion-held"),
    pytest.param("error", "seat-resume", False, False, None, id="command-args-api-error-held"),
    pytest.param("error-local", "seat-resume", False, False, None, id="local-command-output-cannot-clear-recovery-api-error"),
    pytest.param("complete-local-error", "seat-resume", False, True, 0, id="local-command-api-error-cannot-fail-completed-recovery"),
    pytest.param("error-retry", "seat-resume", False, True, 0, id="same-turn-model-retry-clears-recovery-api-error"),
    pytest.param("stale-hook", "start", False, False, None, id="stale-hook-launch-held"),
    pytest.param("missing-id", "start", False, False, None, id="missing-hook-launch-id-held"),
    pytest.param("foreign-history", "start", False, False, None, id="foreign-history-held"),
    pytest.param("missing-marker", "start", False, False, None, id="missing-start-marker-held"),
    pytest.param("duplicate", "start", False, False, None, id="duplicate-start-marker-held"),
])
def test_rit_hooks_history_shared_reader_recovery_turn_fences_mail(
    recovery_reader_case: SimpleNamespace, case: str, kind: str,
    early: bool, completed: bool, offset: int | None,
) -> None:
    current = recovery_reader_case.prepare(case, kind=kind, early=early)
    rt, rec = current.rt, current.rec
    prompt, started = current.launch.prompt, current.started_at
    attempts = rt.store.get(current.mid)["attempts"]
    assert current.launch.before is None
    if case not in ("stale-hook", "missing-id"):
        hook = json.loads((current.history.seat_home / ".session.json").read_text())
        assert hook == {"start_id": rec["start_id"], "session_id": current.launch.sid,
                        "transcript_path": str(current.rollout), "source": current.launch.source}
        row = current.history.current(Path(rt.team.manifest).stem, current.key, rec["start_id"])
        assert row is not None
        assert row["conversation_id"] == current.launch.sid and row["delivery_id"] == rec["delivery_id"]
    if current.prior is not None:
        assert current.launch.sid == current.prior.sid
        assert current.launch.binding["delivery_id"] != current.prior.binding["delivery_id"]
        assert rec["start_id"] != current.prior.start_id
        assert current.previous_completed_at is not None and current.previous_completed_at < started
    if not early:
        evidence = recovery_evidence(rt, current.key, rec)
        assert evidence is None or evidence[0] == "none"
        recovery_turn(rt, current.key, rec, "idle", current.now)
        episode_record = rec["no_turn"]
        episode = episode_record.copy()
        assert rec["recovery_pending"] is True
        assert rt.store.get(current.mid)["state"] == "held"
        if case == "prior":
            data = recovery_start_turn(current.prior.prompt, started)
        elif case == "missing-marker":
            data = recovery_start_turn(prompt.rsplit(" [delivery ", 1)[0], started)
        elif case == "meta-marker":
            rows = [json.loads(line) for line in recovery_start_turn(prompt, started).splitlines()]
            rows[0]["message"]["content"] = rows[0]["message"]["content"].replace(
                f" [delivery {rec['delivery_id']}]", "", 1,
            )
            data = b"".join((json.dumps(row) + "\n").encode() for row in rows)
        elif case == "intervening":
            data = recovery_start_turn("unrelated work", started) + recovery_start_turn(prompt, started + 2)
        elif case in ("abort", "unfinished", "command-unfinished"):
            outcome = "unfinished" if case == "command-unfinished" else case
            data = recovery_start_turn(prompt, started, outcome) + recovery_start_turn("later unrelated work", started + 2)
        elif case == "interrupted-retry":
            rows = [json.loads(line) for line in recovery_start_turn(prompt, started, "error-retry").splitlines()]
            interrupted = {
                "type": "user", "timestamp": datetime.fromtimestamp(started + 3, timezone.utc).isoformat(),
                "message": {"role": "user", "content": "[Request interrupted by user]"},
            }
            rows.insert(-1, interrupted)
            rows[-1]["timestamp"] = datetime.fromtimestamp(started + 4, timezone.utc).isoformat()
            data = b"".join((json.dumps(row) + "\n").encode() for row in rows)
        else:
            outcome = case if case in ("error", "error-local", "error-retry", "complete-local-error") else "complete"
            data = recovery_start_turn(prompt, started, outcome)
            if case == "duplicate":
                data += recovery_start_turn(prompt, started + 2)
        with current.rollout.open("ab") as transcript:
            transcript.write(data)
        if case == "interrupted-retry":
            observed = recovery_evidence(rt, current.key, rec)
            assert observed is not None and observed[0] == "aborted"
    else:
        assert "no_turn" not in rec
        assert rt.store.get(current.mid)["state"] == ("held" if case == "unrelated-hold" else "queued")
    if case == "foreign-history":
        rows = [json.loads(line) for line in current.history.path.read_text().splitlines()]
        rows[-1]["team"] = "foreign-team"
        current.history.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    for step in (1, 2):
        recovery_turn(rt, current.key, rec, "idle", current.now + step)
        assert rec["recovery_pending"] is not completed
        saved = rt.store.get(current.mid)
        assert (saved["state"], saved["attempts"], saved["body"]) == (
            "queued" if completed and case != "unrelated-hold" else "held", attempts, "new work after recovery",
        )
        if completed:
            assert offset is not None
            assert "no_turn" not in rec
            assert rec["last_completed_turn_started_at"] == started + offset
        else:
            assert rec["no_turn"] is episode_record and rec["no_turn"] == episode
            assert rec.get("last_completed_turn_started_at") == current.previous_completed_at
            if case in ("error", "error-local"):
                assert rec["recovery_failed"] == "api_error"
                assert episode["recovery"] == ["startup"]
    assert len([line for line in current.logs if line.startswith("fault:")]) == int(not early)

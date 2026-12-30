# codechi:test rit
import json
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.hooks.claude_session import claude_session
from dan.hooks.codex_thread import codex_thread
from dan.hooks.session import Session
from dan.program.hooks import LocalPorts
from dan.team.team_thread_record import thread_record

from recovery_helpers.cold_start_case import cold_start_case


def _session_start(
    case: SimpleNamespace, start_id: str | None, session_id: str | None, source: str,
    *, transcript_path: Path | None = None, harness: str = "codex",
) -> None:
    env = dict(case.ports.env)
    if start_id is None:
        env.pop("CODETEAM_START_ID", None)
    else:
        env["CODETEAM_START_ID"] = start_id
    payload = {
        "cwd": str(case.team.home), "hook_event_name": "SessionStart", "source": source,
        "transcript_path": str(transcript_path) if transcript_path is not None else None,
    }
    if session_id is not None:
        payload["session_id"] = session_id
    ctx = Session(
        LocalPorts(env), env, root=Path(__file__).resolve().parents[2], cwd=str(case.team.home),
        python="python3", parent_pid=123, stdin=StringIO(json.dumps(payload)),
        stdout=StringIO(), stderr=StringIO(),
    )
    if harness == "claude":
        claude_session(ctx, payload)
    else:
        assert harness == "codex"
        codex_thread(ctx)


@pytest.mark.parametrize("cold_start_case", ["files"], indirect=True)
@pytest.mark.parametrize("source,start_id,session_id,accepted", [
    pytest.param("startup", "current-start", "shared-thread", True, id="current-launch"),
    pytest.param("resume", "current-start", "shared-thread", True, id="resume-same-conversation"),
    pytest.param("resume", "previous-start", "shared-thread", False, id="stale-launch-same-conversation"),
    pytest.param("startup", None, "shared-thread", False, id="missing-launch-id"),
    pytest.param("resume", "current-start", None, False, id="missing-session-keeps-stale-record"),
])
def test_rit_codex_thread_thread_record_accepts_only_exact_launch(
    cold_start_case: SimpleNamespace, source: str, start_id: str | None,
    session_id: str | None, accepted: bool,
) -> None:
    case = cold_start_case.first
    seat = case.team.session("Backporter")
    assert seat is not None
    target = case.team.ports.seats.launch_target(case.team.team_json(), seat.key)
    seat_home = Path(target.session_dir)
    _session_start(case, "previous-start", "shared-thread", "startup")
    _session_start(case, start_id, session_id, source)
    expected_launch = (Path(case.team.manifest).stem, seat.key, "current-start")

    if accepted:
        bound = thread_record(case.ports.files, seat_home, recovery=expected_launch)
        assert bound is not None
        assert bound["thread_id"] == "shared-thread"
        assert bound["start_id"] == "current-start"
    else:
        with pytest.raises(ValueError):
            thread_record(case.ports.files, seat_home, recovery=expected_launch)

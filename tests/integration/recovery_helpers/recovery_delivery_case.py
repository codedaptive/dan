from collections.abc import Callable, Iterator
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.mailstore import SqliteMailStore
from dan.fakes.clock import FakeClock
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.constants import RESUME_LINE
from dan.scheduler.record_start import record_start
from dan.team.team_launch_history import LaunchHistory

from recovery_helpers.cold_start_case import cold_start_case
from recovery_helpers.recovery_runtime import recovery_runtime
from test_rit_recovery_launch_binding import _session_start


class _Transport:
    def __init__(self) -> None:
        self.submit: Callable[[str, str], bool] | None = None

    def queue(self, thread_id: str, text: str) -> bool:
        assert self.submit is not None
        return self.submit(thread_id, text)

    def deliver(self, agent_name: str, text: str) -> bool:
        raise AssertionError("A bound Codex conversation must use its queue")


@pytest.fixture
def recovery_delivery_case(
    cold_start_case: SimpleNamespace, tmp_path: Path,
) -> Iterator[SimpleNamespace]:
    case = cold_start_case.first
    team, files = case.team, case.ports.files
    seat = team.session("Backporter")
    assert seat is not None and seat.harness == "codex"
    clock = FakeClock(datetime(2026, 1, 1, 10, tzinfo=timezone.utc).timestamp())
    terminals = FakeTerminals()
    terminal = terminals.run("recovery", str(team.home), ["isolated-codex-endpoint"])
    terminals.report(terminal.address, "idle")
    terminals.write(terminal.address, "────────────────────\n› Ask Codex to do anything\n────────────────────\n")
    seat_home = Path(team.ports.seats.launch_target(team.team_json(), seat.key).session_dir)
    rollout = tmp_path / "delivery-rollout.jsonl"
    rollout.write_bytes(b"")
    _session_start(case, "current-start", "shared-thread", "startup", transcript_path=rollout)
    rec = {"start_id": "current-start", "starting_at": clock.now(), "harness": "codex",
           "recovery_pending": False, "seq": 1}
    rec["launch_draft"] = LaunchHistory.draft(
        str(seat_home), Path(team.manifest).stem, seat.key, "current-start", clock.now(),
        {"kind": "start", "conversation_id": None},
    )
    record_start(rec, terminal.address, clock.now(), "mail", None)
    logs: list[str] = []
    assert LaunchHistory.settle(files, logs.append, seat.key, rec)
    history = LaunchHistory(files, seat_home)
    original_history = history.path.read_bytes()
    transport = _Transport()
    with closing(SqliteMailStore(tmp_path / "delivery-messages.db", files=files, clock=clock)) as store:
        mid = store.add("runtime", "loop", "RUNTIME", seat.display, seat.key, RESUME_LINE)
        mail = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "work after recovery")
        rec["refresh_mids"] = [mid]
        rt = recovery_runtime(case, clock, store, terminals, transport, logs)
        yield SimpleNamespace(
            rt=rt, rec=rec, state={seat.key: rec}, seat=seat, mid=mid, mail=mail,
            rollout=rollout, history=history, original_history=original_history,
            transport=transport, logs=logs, clock=clock,
        )

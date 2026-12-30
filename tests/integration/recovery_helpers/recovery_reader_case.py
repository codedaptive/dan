import json
import shlex
from collections.abc import Iterator
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.mailstore import SqliteMailStore
from dan.fakes.clock import FakeClock
from dan.fakes.terminals import FakeTerminals
from dan.model.scheduler import START_GRACE_S
from dan.scheduler.recovery_evidence import recovery_evidence
from dan.scheduler.recovery_turn import recovery_turn
from dan.team.team_launch_history import LaunchHistory

from recovery_helpers.cold_start_case import cold_start_case
from recovery_helpers.recovery_runtime import recovery_runtime
from recovery_helpers.recovery_start_turn import recovery_start_turn
from test_rit_recovery_launch_binding import _session_start


class _NoDelivery:
    def deliver(self, agent_name: str, text: str) -> bool:
        raise AssertionError("Startup proof must release stored mail without delivering it")


@pytest.fixture
def recovery_reader_case(
    cold_start_case: SimpleNamespace, tmp_path: Path,
) -> Iterator[SimpleNamespace]:
    case = cold_start_case.first
    team, files = case.team, case.ports.files
    seat = team.session("Backporter")
    assert seat is not None and seat.kind == "staff" and seat.harness == "claude"
    clock = FakeClock(datetime(2026, 1, 1, 10, tzinfo=timezone.utc).timestamp())
    team.ports = replace(team.ports, clock=clock)
    target = team.ports.seats.launch_target(team.team_json(), seat.key)
    seat_home = Path(target.session_dir)
    for folder in (team.dir / "launch", seat_home, Path(target.cwd)):
        folder.mkdir(parents=True, exist_ok=True)
    Path(case.ports.env["CODETEAM_CLAUDE_JSON"]).write_text(json.dumps({}))
    refusal = team.launch_refusal(seat)
    assert refusal is None, refusal
    rollout = tmp_path / "startup-rollout.jsonl"
    rollout.write_bytes(b"")
    active = SimpleNamespace(rollout=rollout, mode="bootstrap", early=False)
    launches: list[SimpleNamespace] = []
    state: dict = {}
    logs: list[str] = []

    def on_start(address: str, argv: list[str], env: dict[str, str]) -> None:
        assert argv[0] == "bash" and len(argv) == 2
        script = files.read_text(Path(argv[1]))
        command = shlex.split(script[script.index("\nexec ") + 1:])
        source = "resume" if "--resume" in command else "startup"
        sid = command[command.index("--resume" if source == "resume" else "--session-id") + 1]
        claim = json.loads(files.read_text(team.state_path()))[seat.key]
        binding = claim["launch_draft"]["record"].copy()
        prompt, delivery_id = command[-1], claim["delivery_id"]
        assert isinstance(delivery_id, str) and delivery_id
        assert prompt.endswith(f" [delivery {delivery_id}]") and prompt.count("[delivery ") == 1
        assert binding["delivery_id"] == delivery_id and binding["start_id"] == claim["start_id"]
        assert "new work after recovery" not in prompt
        exported = [shlex.split(line)[1] for line in script.splitlines()
                    if line.startswith("export CODETEAM_START_ID=")]
        assert exported == [f"CODETEAM_START_ID={claim['start_id']}"]
        hook_id = None if active.mode == "missing-id" else (
            "previous-start" if active.mode == "stale-hook" else claim["start_id"])
        path = active.rollout
        _session_start(case, hook_id, sid, source, transcript_path=path, harness="claude")
        if active.early:
            path.write_bytes(recovery_start_turn(prompt, claim["starting_at"]))
            clock.sleep(2)
        before = recovery_evidence(rt, seat.key, claim)
        launches.append(SimpleNamespace(prompt=prompt, sid=sid, source=source, binding=binding,
                                         before=before, start_id=claim["start_id"]))

    terminals = FakeTerminals(on_start=on_start)
    with closing(SqliteMailStore(tmp_path / "messages.db", files=files, clock=clock)) as store:
        rt = recovery_runtime(case, clock, store, terminals, _NoDelivery(), logs)

        def prepare(mode: str, *, kind: str = "start", early: bool = False) -> SimpleNamespace:
            prior = None
            if kind == "resume":
                assert rt.start(seat, state)
                prior = launches[-1]
                rollout.write_bytes(recovery_start_turn(prior.prompt, clock.now()))
                recovery_turn(rt, seat.key, state[seat.key], "idle", clock.now() + 2)
                assert state[seat.key]["recovery_pending"] is False
                team.save_state(state)
                resumed = team.ports.seats.launch_target(team.team_json(), seat.key, prior.sid).transcript
                assert resumed is not None
                resumed = Path(resumed)
                assert resumed.is_relative_to(Path(case.ports.env["HOME"]))
                resumed.parent.mkdir(parents=True, exist_ok=True)
                resumed.write_bytes(rollout.read_bytes())
                active.rollout = resumed
                terminals.exit(state[seat.key]["address"], 0)
                clock.sleep(START_GRACE_S + 10)
            if kind == "seat-resume":
                state[seat.key] = {"seat_resume": seat.key}
                team.save_state(state)
            mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "new work after recovery")
            if not early or mode == "unrelated-hold":
                store.mark(mid, "held", "held independently of recovery" if mode == "unrelated-hold"
                           else "waiting for this launch's recovery")
            previous_completed_at = state.get(seat.key, {}).get("last_completed_turn_started_at")
            active.mode, active.early = mode, early
            assert rt.start(seat, state, resume=kind == "resume")
            rec, launch = state[seat.key], launches[-1]
            assert launch.before is None
            assert rec["start_id"] == launch.start_id and rec["delivery_id"] == launch.binding["delivery_id"]
            assert rec["address"] == terminals.get(seat.agent).address
            if kind == "seat-resume":
                assert launch.prompt.startswith(f"/seat-resume {seat.key} ")
            if prior is not None:
                assert launch.sid == prior.sid and launch.source == "resume"
                assert launch.start_id != prior.start_id and launch.binding["delivery_id"] != prior.binding["delivery_id"]
            return SimpleNamespace(
                rt=rt, rec=rec, key=seat.key, logs=logs, mid=mid, rollout=active.rollout,
                history=LaunchHistory(files, seat_home), launch=launch, prior=prior,
                started_at=rec["starting_at"], now=clock.now() + START_GRACE_S + 10,
                previous_completed_at=previous_completed_at,
            )

        def restart() -> SimpleNamespace:
            team.save_state(state)
            terminals.exit(state[seat.key]["address"], 0)
            clock.sleep(START_GRACE_S + 10)
            return prepare("unfinished")

        yield SimpleNamespace(prepare=prepare, restart=restart)

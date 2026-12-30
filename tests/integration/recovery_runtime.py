from types import SimpleNamespace
from typing import Any, cast

from dan.fakes.herdr_app import FakeHerdrApp
from dan.ports.clock import Clock
from dan.ports.mailstore import MailStore
from dan.ports.scheduler import SchedulerPorts, Transport
from dan.ports.terminals import Terminals
from dan.scheduler.runtime import Runtime
from dan.screen import codex_screen, reader
from dan.transcripts.turn_evidence import turn_evidence


class _Unavailable:
    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"Recovery must not use external service {name}")


def recovery_runtime(
    case: SimpleNamespace, clock: Clock, store: MailStore, terminals: Terminals,
    transport: Transport, logs: list[str],
) -> Runtime:
    unavailable = cast(Any, _Unavailable())
    ports = SchedulerPorts(
        files=case.ports.files, clock=clock, git=unavailable, session_git=unavailable, ledger=unavailable,
        proc=unavailable, panes=unavailable, herdr_app=FakeHerdrApp(available=False),
        open_terminals=lambda _env: terminals, store=store, transport=transport, screen=reader,
        question=codex_screen.QUESTION, docs_queue=unavailable, disk_free_gib=unavailable,
        net=unavailable, open_team=unavailable, model_turns=unavailable, resume_turn=unavailable,
        context=lambda _name: None, child_env=lambda: {}, sweep_script="",
    )
    return Runtime(case.team, ports, logs.append, codex_screen=codex_screen, turn_evidence=turn_evidence)

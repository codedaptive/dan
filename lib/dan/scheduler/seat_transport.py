from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.ports.scheduler import Transport

from .codex_bin import codex_bin
from .codex_pane_transport import CodexPaneTransport
from .codex_queue_transport import CodexQueueTransport
from .codex_seat import codex_seat
from .codex_seat_text import codex_seat_text
from .codex_thread_id import codex_thread_id
from .orc_send import orc_send
from .prepare_point import launch_context

if TYPE_CHECKING:
    from .runtime import Runtime

_TYPED = ("/compact", "/clear")


def seat_transport(rt: Runtime, s: Session, rec: dict, text: str) -> tuple[Transport | None, str]:
    """The transport and the text it carries. A Codex seat has no transport for queued text until its hook has
    recorded a thread, so that mail waits. The typed commands go to the pane either way."""
    if not codex_seat(rt, s.key):
        return rt.transport, text
    ctx = launch_context(rt.files, rt.team.dir / "launch" / f"{s.key}.sh")
    text = codex_seat_text(rt, s, rec, text, ctx)
    home = rt.ports.child_env().get("HOME")
    thread = codex_thread_id(rt.files, ctx, s.key)
    if thread:
        rec["sid"] = thread
    pane = CodexPaneTransport(herdr=rt.herdr, clock=rt.clock)
    if text in _TYPED:
        return pane, text
    if not thread:
        return None, text
    return CodexQueueTransport(
        codex=codex_bin(rt.team.settings.install_record), thread=thread,
        proc=rt.ports.proc, clock=rt.clock, pane=pane, files=rt.files,
        fault_path=fault_log_path(home) if home else None, folder=str(s.cwd), log=rt.log,
        orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"), send=orc_send(rt)), text

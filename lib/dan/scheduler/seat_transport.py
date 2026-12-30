from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.model.harness import Harness
from dan.model.mail import RUNTIME
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.ports.scheduler import Transport

from .codex_bin import codex_bin
from .codex_launch_thread import codex_launch_thread
from .codex_pane_transport import CodexPaneTransport
from .codex_queue_transport import CodexQueueTransport
from .codex_seat_text import codex_seat_text
from .compaction_resume_text import compaction_resume_text
from .constants import RESUME_LINE
from .orc_send import orc_send
from .wakes import wakes

if TYPE_CHECKING:
    from .runtime import Runtime

_TYPED = ("/compact", "/clear")


def _oldest_typable(rec: dict, msgs: list) -> list:
    """The oldest command or waking mail, alone; empty when only ride-along or no-wake mail is offered."""
    return sorted((m for m in msgs if m["kind"] == RUNTIME or wakes(m, rec)), key=lambda m: m["id"])[:1]


def seat_transport(rt: Runtime, s: Session, rec: dict, msgs: list) -> tuple[Transport | None, list, str, bool]:
    harness = rt.seat_harness(rt.team.data.manifest, s.key)
    if harness != Harness.CODEX:
        native = harness in (Harness.AGY, Harness.GROK)
        transport = CodexPaneTransport(herdr=rt.herdr, clock=rt.clock) if native else rt.transport
        text = rt.message_text(s, msgs)
        if text == RESUME_LINE:
            text = compaction_resume_text(rt, s, ".claude/commands/recover-from-compact.md")
        return transport, msgs, text, False
    ctx, thread, first_due = codex_launch_thread(rt, s.key, rec)
    if first_due:
        msgs = _oldest_typable(rec, msgs)
        if not msgs:
            return None, msgs, "", False
    text = codex_seat_text(rt, s, rec, rt.message_text(s, msgs), ctx)
    home = rt.ports.child_env().get("HOME")
    if thread:
        rec["sid"] = thread
    pane = CodexPaneTransport(herdr=rt.herdr, clock=rt.clock)
    if text in _TYPED:
        return pane, msgs, text, False
    if not thread:
        return pane if first_due else None, msgs, text, first_due
    return CodexQueueTransport(
        codex=codex_bin(rt.team.settings.install_record), thread=thread,
        proc=rt.ports.proc, clock=rt.clock, pane=pane, files=rt.files,
        fault_path=fault_log_path(home) if home else None, folder=str(s.cwd), log=rt.log,
        orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"), send=orc_send(rt)), msgs, text, False

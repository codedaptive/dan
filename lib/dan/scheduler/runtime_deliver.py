import json
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from dan.model.errors import Refused, TerminalError
from dan.model.mail import RUNTIME
from dan.model.team import Session
from dan.policy.at_input import AT_INPUT
from dan.team.team_launch_history import LaunchHistory
from dan.team.team_recovery_prompt import recovery_prompt
from dan.team.team_thread_record import thread_record

from .record_delivery import record_delivery
from .recorded_address import recorded_address
from .recovery_clear import record_sent, submit_binding
from .recovery_no_turn import recovery_no_turn
from .refresh_in_progress import refresh_in_progress, tracked_recovery
from .runtime_redeliver import _fence_recovery
from .seat_status import seat_status
from .timed_wake_sent import timed_wake_sent
from .transcript_state import transcript_state


class _CodexQueue(Protocol):
    def queue(self, thread_id: str, text: str) -> bool: ...


def _thread_id(self, s: Session, rec: dict) -> str | None:
    folder = self.team.ports.seats.launch_target(self.team.team_json(), s.key).session_dir
    path, starting_at = folder / ".thread.json", rec.get("starting_at")
    try:
        if (start_id := rec.get("start_id")) is not None:
            team = Path(self.team.manifest).stem
            record = thread_record(self.files, folder, recovery=(team, s.key, start_id))
            if not record:
                return None
            launch = LaunchHistory(self.files, folder).current(team, s.key, start_id)
            return record["thread_id"] if launch and launch["conversation_id"] == record["thread_id"] else None
        if starting_at is not None and self.files.info(path).mtime < starting_at:
            return None
        record = json.loads(self.files.read_text(path))
    except (OSError, ValueError):
        return None
    thread_id = record.get("thread_id") if isinstance(record, dict) else None
    return thread_id if isinstance(thread_id, str) and thread_id.strip() else None


def _codex_queued(self, s: Session, thread_id: str, text: str) -> bool:
    transport: _CodexQueue = self.transport
    why = "the transport has no queue"
    if hasattr(transport, "queue"):
        try:
            if transport.queue(thread_id, text):
                return True
            why = "not taken"
        except Refused as e:
            why = e.code
    self.log(f"fault: codex queue for {s.display} not used ({why}); falling back to hc")
    return False


def _composer_free(self, s: Session, rec: dict) -> bool:
    screen = self.screen(s, rec)
    if screen is None or not self.codex_screen.composer_ready(screen):
        return False
    try:
        terminal = self.terminals.get(recorded_address(rec))
    except TerminalError:
        return False
    return seat_status(terminal.status) in AT_INPUT

def _typed_turn(self, s: Session, address: str, text: str) -> tuple[bool, float]:
    """(whether a turn started, when Enter submitted the typed text)."""
    try:
        self.terminals.type_text(address, text)
    except TerminalError as e:
        raise Refused(e.kind) from e
    self.clock.sleep(1.0)
    submitted_at = self.clock.now()
    try:
        self.terminals.keys(address, ["enter"])
        for attempt in range(11):
            if attempt:
                self.clock.sleep(0.1)
            if seat_status(self.terminals.get(address).status) == "working":
                return True, submitted_at
    except TerminalError as e:
        self.log(f"codex pane submit for {s.display} not confirmed ({e.kind})")
    return False, submitted_at

def _transmit(self, s: Session, rec: dict, msgs, text: str) -> tuple[bool, str | None, float] | None:
    """(started, path, when the accepting or last attempt submitted), or None while nothing can be sent."""
    if getattr(s, "harness", "claude") != "codex":
        submitted_at = self.clock.now()
        return self.transport.deliver(s.agent, text), None, submitted_at
    compact = msgs[0]["kind"] == RUNTIME and msgs[0]["body"] == "/compact"
    if not compact:
        thread_id = _thread_id(self, s, rec)
        if thread_id is None:
            if rec.get("start_id") is not None:
                recovery_no_turn(self, s.key, rec, "codex-binding",
                                 "no Codex thread record from its current start; its mail waits until one appears",
                                 self.clock.now())
            return None
        submitted_at = self.clock.now()
        if _codex_queued(self, s, thread_id, text):
            return True, "codex queue", submitted_at
    if not _composer_free(self, s, rec):
        return None
    if compact:
        self.log(f"codex compact for {s.display}: typing bare /compact through hc")
    started, submitted_at = _typed_turn(self, s, recorded_address(rec), text)
    return started, "hc", submitted_at


def _hold(self, s: Session, msgs, why: str):
    """Marks msgs held with why as the note: they wait until something changes for s, not retried each tick."""
    for m in msgs:
        self.store.mark(m["id"], "held", why)
    self.log(f"deliver {', '.join('#%d' % m['id'] for m in msgs)} to {s.display}: held ({why}) until "
             f"something changes for it")


def _delivered(self, s: Session, rec: dict, msgs, started: bool, slash: bool, submitted_at: float,
               delivery_id: str | None, binding: dict | None):
    command = msgs[0]["body"] if msgs[0]["kind"] == RUNTIME else ""
    compacting = command.startswith("/compact")
    rec.update({"delivered_at": self.clock.now(), "awaiting_turn": started or compacting,
                "last_mids": [m["id"] for m in msgs], "slash_sent": slash,
                "last_mid": None, "delivered_seq": rec.get("seq"), "compacting": compacting})
    rec.update(timed_wake_sent(rec, rec["last_mids"], rec["delivered_at"]))
    if rec["compacting"] and msgs[0]["id"] in (rec.get("refresh_mids") or ()):
        rec["refreshed_at"] = rec["delivered_at"]
    if command == "/clear":
        rec["cleared_at"] = rec["delivered_at"]
    record_sent(self, s.key, rec, msgs, delivery_id if started else None, binding, submitted_at)


def _mid_refresh_turn(self, rec: dict) -> bool:
    if not rec.get("refresh_mids") or rec.get("status") not in AT_INPUT:
        return False
    path = self.transcript(rec)
    return bool(path) and transcript_state(self.files, path)[0] == "in-turn"


def _tagged(self, rec: dict, msgs, text: str, binding: dict | None) -> tuple[str, str | None]:
    """The prompt to send and, for the tracked recovery line or mail into a cleared conversation, the fresh delivery id
    it carries."""
    tracked = tracked_recovery(self, rec) and rec["refresh_mids"][-1] in [m["id"] for m in msgs]
    cleared_mail = binding and binding["cleared"] and all(m["kind"] != RUNTIME for m in msgs)
    if not (tracked or cleared_mail):
        return text, None
    delivery_id = str(uuid4())
    return recovery_prompt(text, delivery_id), delivery_id


def _send(self, s: Session, rec: dict, msgs, st):
    mids = [m["id"] for m in msgs]
    ready, binding = submit_binding(self, s.key, rec)
    if not ready:
        return
    text, delivery_id = _tagged(self, rec, msgs, self.message_text(s, msgs), binding)
    try:
        sent = _transmit(self, s, rec, msgs, text)
    except Refused as e:
        _hold(self, s, msgs, e.code)
        _fence_recovery(self, s.key, rec, mids)
        return
    if sent is None:
        return
    started, path, submitted_at = sent
    record_delivery(rec, mids, recorded_address(rec), path)
    for mid in mids:
        self.store.mark(mid, "delivered")
    slash = text.startswith("/") and (path != "hc" or started)
    if not started and not slash:
        self.redeliver(s, mids, st)
        return
    _delivered(self, s, rec, msgs, started, slash, submitted_at, delivery_id, binding)
    self.log(f"deliver {', '.join('#%d %s' % (m['id'], m['kind']) for m in msgs)} to {s.display}")


def _behind_recovery(self, rec: dict, msgs) -> bool:
    """Whether msgs stay queued behind a recovery turn: this start's, or a tracked compaction's."""
    if rec.get("recovery_pending"):
        return True
    tracked = rec.get("refresh_mids") or ()
    return (any(m["id"] not in tracked for m in msgs) and tracked_recovery(self, rec)
            and refresh_in_progress(self, rec))


def deliver(self, s: Session, mids, st):
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    msgs = [m for m in (self.store.get(x) for x in mids) if m]
    if not msgs:
        return
    rec = st.setdefault(s.key, {})
    if "recovery" in (rec.get("no_turn") or {}) or _behind_recovery(self, rec, msgs):
        return
    if self.terminals is None or recorded_address(rec) is None:
        _hold(self, s, msgs, "not_found")
        return
    if _mid_refresh_turn(self, rec) or self.screen_hold(s, st, esc_ok=True, leave_view=True):
        return
    _send(self, s, rec, msgs, st)

import json
from typing import Protocol

from dan.model.errors import Refused
from dan.model.mail import RUNTIME
from dan.model.team import Session
from dan.policy.at_input import AT_INPUT

from .record_delivery import record_delivery
from .recorded_address import recorded_address
from .timed_wake_sent import timed_wake_sent
from .transcript_state import transcript_state


class _CodexQueue(Protocol):
    def queue(self, thread_id: str, text: str) -> bool: ...


def _thread_id(self, s: Session, starting_at: float | None) -> str | None:
    path = self.team.ports.seats.launch_target(self.team.team_json(), s.key).session_dir / ".thread.json"
    try:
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
    self.log(f"fault: codex queue for {s.display} not used ({why}); typing through hc")
    return False


def _transmit(self, s: Session, starting_at: float | None, msgs, text: str) -> tuple[bool, str | None] | None:
    if getattr(s, "harness", "claude") != "codex":
        return self.transport.deliver(s.agent, text), None
    if msgs[0]["kind"] == RUNTIME and msgs[0]["body"] == "/compact":
        self.log(f"codex compact for {s.display}: typing bare /compact through hc")
    else:
        thread_id = _thread_id(self, s, starting_at)
        if thread_id is None:
            return None
        if _codex_queued(self, s, thread_id, text):
            return True, "codex queue"
    return self.transport.deliver(s.agent, text), "hc"


def _hold(self, s: Session, msgs, why: str):
    """Marks msgs held with why as the note: they wait until something changes for s, not retried each tick."""
    for m in msgs:
        self.store.mark(m["id"], "held", why)
    self.log(f"deliver {', '.join('#%d' % m['id'] for m in msgs)} to {s.display}: held ({why}) until "
             f"something changes for it")


def _delivered(self, rec: dict, msgs, started: bool, slash: bool):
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


def _mid_refresh_turn(self, rec: dict) -> bool:
    if not rec.get("refresh_mids") or rec.get("status") not in AT_INPUT:
        return False
    path = self.transcript(rec)
    return bool(path) and transcript_state(self.files, path)[0] == "in-turn"


def _send(self, s: Session, rec: dict, msgs, st):
    text = self.message_text(s, msgs)
    try:
        sent = _transmit(self, s, rec.get("starting_at"), msgs, text)
    except Refused as e:
        _hold(self, s, msgs, e.code)
        return
    if sent is None:
        return
    started, path = sent
    record_delivery(rec, [m["id"] for m in msgs], recorded_address(rec), path)
    for m in msgs:
        self.store.mark(m["id"], "delivered")
    slash = text.startswith("/")
    if not started and not slash:
        self.redeliver(s, [m["id"] for m in msgs], st)
        return
    _delivered(self, rec, msgs, started, slash)
    self.log(f"deliver {', '.join('#%d %s' % (m['id'], m['kind']) for m in msgs)} to {s.display}")


def deliver(self, s: Session, mids, st):
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    msgs = [m for m in (self.store.get(x) for x in mids) if m]
    if not msgs:
        return
    rec = st.setdefault(s.key, {})
    if self.terminals is None or recorded_address(rec) is None:
        _hold(self, s, msgs, "not_found")
        return
    if _mid_refresh_turn(self, rec) or self.screen_hold(s, st, esc_ok=True, leave_view=True):
        return
    _send(self, s, rec, msgs, st)

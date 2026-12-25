"""Runtime.deliver: one prompt carrying a session's waiting messages, sent once to its recorded terminal address.

With no terminals or no live recorded address nothing is sent, and the messages are held; a seat with no run record is
still in a herdr pane, and while a person types there its mail stays queued. A slash command is delivered when the send
returns; mail whose send starts no turn goes through Runtime.redeliver."""
from dan.model.errors import HerdrError, Refused
from dan.model.mail import RUNTIME
from dan.model.team import Session
from dan.policy.at_input import AT_INPUT

from .recorded_address import recorded_address
from .timed_wake_sent import timed_wake_sent
from .transcript_state import transcript_state


def _hold(self, s: Session, msgs, why: str):
    """Marks msgs held with why as the note: they wait until something changes for s, not retried each tick."""
    for m in msgs:
        self.store.mark(m["id"], "held", why)
    self.log(f"deliver {', '.join('#%d' % m['id'] for m in msgs)} to {s.display}: held ({why}) until "
             f"something changes for it")


def _typing(self, s: Session, rec: dict) -> bool:
    """Whether a seat with no run record shows unsent text in its herdr pane, logged once until the text goes."""
    if "address" in rec:
        return False
    try:
        text = self.herdr.agent_screen(s.agent)
    except HerdrError:
        text = None
    typing = bool(text and self.ports.screen.draft(text))
    if typing and not rec.get("typing_noted"):
        self.log(f"{s.display}: unsent text in its input box; holding its mail")
    rec["typing_noted"] = typing
    return typing


def _delivered(self, rec: dict, msgs, started: bool, slash: bool):
    """Records the delivery. slash_sent marks a slash command, which plan never redelivers."""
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
        started = self.transport.deliver(s.agent, text)
    except Refused as e:
        _hold(self, s, msgs, e.code)
        return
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
        if not _typing(self, s, rec):
            _hold(self, s, msgs, "not_found")
        return
    if _mid_refresh_turn(self, rec) or self.screen_hold(s, st, esc_ok=True, leave_view=True):
        return
    _send(self, s, rec, msgs, st)

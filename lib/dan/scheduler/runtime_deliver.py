"""Runtime.deliver: one prompt carrying a session's waiting messages.

The identity check runs first, before screen_hold can send any key: mail is typed only into the process this start
recorded, or, with a log line, into a session with a start record from before identities were recorded, until its
next start (typing_refused; SPEC-gortex-additions-2026-11-28, section 3, point 7). What it typed is recorded as
sent_text, so screen_hold can tell the loop's own paste left unsent in the box from a person's text (own_paste);
deliver's screen_hold sends that paste Enter under the same typing_refused check, since mail is typed next."""
from dan.model.errors import Refused
from dan.model.mail import RUNTIME
from dan.model.team import Session
from dan.policy.at_input import AT_INPUT

from .transcript_state import transcript_state
from .typing_refused import typing_refused


def _hold(self, s: Session, msgs, why: str):
    """Marks msgs held with why as the note: they wait until something changes for s, not retried each tick."""
    for m in msgs:
        self.store.mark(m["id"], "held", why)
    self.log(f"deliver {', '.join('#%d' % m['id'] for m in msgs)} to {s.display}: held ({why}) until "
             f"something changes for it")


def deliver(self, s: Session, mids, st):
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    msgs = [m for m in (self.store.get(x) for x in mids) if m]
    if not msgs:
        return
    rec = st.setdefault(s.key, {})
    if rec.get("refresh_mids") and rec.get("status") in AT_INPUT:
        # A ready observation can be stale by the time the loop reaches this seat.
        path = self.transcript(rec)
        if path and transcript_state(self.files, path)[0] == "in-turn":
            return
    owner = typing_refused(self, s, rec, "deliver")
    if owner:
        # Not the process this start recorded: no key and no text, held like the transport's Refused.
        _hold(self, s, msgs, owner)
        return
    if self.screen_hold(s, st, esc_ok=True, leave_view=True, own_paste="mail"):
        # Someone types into it, it stands at a permission prompt, or it shows a subagent's view (screen_hold
        # sends the next key of the walk back to main when its agent list shows main and its input box holds no
        # draft): the mail stays queued and is tried next tick.
        return
    text = self.message_text(s, msgs)
    try:
        self.transport.deliver(s.agent, text)
    except Refused as e:
        _hold(self, s, msgs, e.code)
        return
    for m in msgs:
        self.store.mark(m["id"], "delivered")
    rec.update({"delivered_at": self.clock.now(), "awaiting_turn": True, "last_mids": [m["id"] for m in msgs],
                "last_mid": None, "delivered_seq": rec.get("seq"), "sent_text": text,
                "compacting": msgs[0]["kind"] == RUNTIME and msgs[0]["body"].startswith("/compact")})
    if rec["compacting"] and msgs[0]["id"] in (rec.get("refresh_mids") or ()):
        # A warning issued while compact-now was waiting for this turn end is covered too.
        rec["refreshed_at"] = rec["delivered_at"]
    if msgs[0]["kind"] == RUNTIME and msgs[0]["body"] == "/clear":
        rec["cleared_at"] = rec["delivered_at"]     # its session may go on in a new transcript: follow_clear
    self.log(f"deliver {', '.join('#%d %s' % (m['id'], m['kind']) for m in msgs)} to {s.display}")

from dan.model.errors import Refused
from dan.model.mail import RUNTIME
from dan.model.scheduler import READY
from dan.model.team import Session

from .codex_pane_transport import CodexPaneTransport
from .screen_for_seat import screen_for_seat
from .seat_transport import seat_transport
from .transcript_state import transcript_state
from .typing_refused import typing_refused


def _hold(self, s: Session, msgs, why: str):
    """Marks msgs held with why as the note: they wait until something changes for s, not retried each tick."""
    for m in msgs:
        self.store.mark(m["id"], "held", why)
    self.log(f"deliver {', '.join('#%d' % m['id'] for m in msgs)} to {s.display}: held ({why}) until "
             f"something changes for it")


def _record_delivery(self, s, rec, msgs, text):
    for m in msgs:
        self.store.mark(m["id"], "delivered")
    rec.update({"delivered_at": self.clock.now(), "awaiting_turn": True, "last_mids": [m["id"] for m in msgs],
                "last_mid": None, "alerted": False, "delivered_seq": rec.get("seq"), "sent_text": text,
                "compacting": msgs[0]["kind"] == RUNTIME and msgs[0]["body"].startswith("/compact")})
    if rec["compacting"] and msgs[0]["id"] in (rec.get("refresh_mids") or ()):
        rec["refreshed_at"] = rec["delivered_at"]
    if msgs[0]["kind"] == RUNTIME and msgs[0]["body"] == "/clear":
        rec["cleared_at"] = rec["delivered_at"]
    self.log(f"deliver {', '.join('#%d %s' % (m['id'], m['kind']) for m in msgs)} to {s.display}")


def _can_type(self, s, st, rec, msgs):
    if rec.get("refresh_mids") and rec.get("status") in READY:
        path = self.transcript(rec)
        if path and transcript_state(self.files, path)[0] == "in-turn":
            return False
    owner = typing_refused(self, s, rec, "deliver")
    if owner:
        _hold(self, s, msgs, owner)
        return False
    return not self.screen_hold(s, st, esc_ok=True, leave_view=True, own_paste="mail")


def _screen_takes_text(self, s, rec, first_mail) -> bool:
    screen = self.screen(s)
    if first_mail and not CodexPaneTransport.composer_ready(screen_for_seat(self, s), screen):
        return False
    if screen is None:
        return rec.get("status") in READY
    return screen_for_seat(self, s).permission_prompt(screen) is None


def deliver(self, s: Session, mids, st) -> None:
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    msgs = [m for m in (self.store.get(x) for x in mids) if m]
    if not msgs:
        return
    rec = st.setdefault(s.key, {})
    if not _can_type(self, s, st, rec, msgs):
        return
    transport, selected, text, first_mail = seat_transport(self, s, rec, msgs)
    if transport is None or not _screen_takes_text(self, s, rec, first_mail):
        return
    try:
        transport.deliver(s.agent, text)
    except Refused as e:
        _hold(self, s, msgs, e.code)
        return
    if first_mail:
        rec["first_mail_typed"] = selected[0]["id"]
    _record_delivery(self, s, rec, selected, text)

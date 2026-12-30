from dataclasses import replace

from dan.model.errors import Refused
from dan.model.scheduler import READY
from dan.model.team import Session

from .codex_pane_transport import CodexPaneTransport
from .codex_queue_transport import CodexQueueTransport
from .confirm_codex_enter import confirm_codex_enter
from .record_delivery import record_delivery
from .runtime_seat_keys import exit_unshown, pane_due, pane_refused, pane_sent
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


def _can_type(self, s, st, rec, msgs):
    if rec.get("refresh_mids") and rec.get("status") in READY:
        path = self.transcript(rec)
        if path and transcript_state(self.files, path)[0] == "in-turn":
            return False
    owner = typing_refused(self, s, rec, "deliver")
    if owner:
        _hold(self, s, msgs, owner)
        return False
    return not (self.screen_hold(s, st, esc_ok=True, leave_view=True, own_paste="mail")
                or exit_unshown(self, s, rec))


def _screen_takes_text(self, s, rec, first_mail) -> bool:
    screen = self.screen(s)
    if first_mail and not CodexPaneTransport.composer_ready(screen_for_seat(self, s), screen):
        return False
    if screen is None:
        return rec.get("status") in READY
    return screen_for_seat(self, s).permission_prompt(screen) is None


def _without_pane_sends(transport):
    """transport with its pane typing deferred; its other routes stay."""
    if isinstance(transport, CodexQueueTransport):
        return replace(transport, pane=replace(transport.pane, deferred=True))
    if isinstance(transport, CodexPaneTransport):
        return replace(transport, deferred=True)
    return transport


def _hand_over(self, s: Session, rec: dict, msgs, transport, text) -> tuple[bool, bool]:
    """Returns (the text reached the seat, it was submitted); a refusal holds msgs, a deferral leaves them."""
    if not pane_due(self, rec):
        transport = _without_pane_sends(transport)
    try:
        transport.deliver(s.agent, text)
    except CodexPaneTransport.Deferred:
        return False, False
    except CodexPaneTransport.EnterRefused as e:
        _hold(self, s, msgs, e.code)
        pane_refused(self, s, rec, "codex-enter-failed", {"tag": "mail", "pane": e.pane})
        return True, False
    except Refused as e:
        _hold(self, s, msgs, e.code)
        if isinstance(transport, (CodexPaneTransport, CodexQueueTransport)):
            pane_refused(self, s, rec, None)
        return False, False
    if isinstance(transport, CodexPaneTransport):
        pane_sent(self, rec)
    return True, True


def _typed_ids(rec: dict) -> set:
    records = (rec.get("enter_pending"), *rec.get("enter_unconfirmed", ()))
    return {mid for typed in records if typed for mid in typed["mids"]}


def _offered(self, rec: dict, mids, earlier: set) -> list:
    """The messages for mids, without those this call has settled from an earlier typing."""
    settled = earlier - _typed_ids(rec)
    return [m for m in (self.store.get(x) for x in mids if x not in settled) if m]


def _not_yet_taken(self, s: Session, rec: dict, mids, earlier: set) -> list:
    """The messages to type, after settling those Codex turns out to have taken from an earlier typing."""
    for typed in list(rec.get("enter_unconfirmed", ())):
        if set(mids) & set(typed["mids"]):
            confirm_codex_enter(self, s, rec, typed)
    return _offered(self, rec, mids, earlier)


def _enter_still_pending(self, s: Session, st) -> bool:
    """True when this call must type nothing: text typed earlier still waits for its Enter, or just got it."""
    rec = st.get(s.key, {})
    if "enter_pending" not in rec:
        return False
    hold = self.screen_hold(s, st, esc_ok=True, leave_view=True, own_paste="mail")
    return bool(hold) or "enter_pending" in rec


def _record_typed(self, s: Session, rec: dict, selected: list, text: str, submitted: bool, typed_at: float):
    ids = [m["id"] for m in selected]
    if "enter_unconfirmed" in rec:
        rec["enter_unconfirmed"] = [t for t in rec["enter_unconfirmed"] if not set(ids) & set(t["mids"])]
    if not submitted:
        rec.update({"sent_text": text, "enter_pending": {"mids": ids, "text": text, "at": typed_at}})
        return
    for mid in ids:
        self.store.mark(mid, "delivered")
    record_delivery(self, s, rec, selected, text)


def deliver(self, s: Session, mids, st) -> None:
    earlier = _typed_ids(st.get(s.key, {}))
    if _enter_still_pending(self, s, st):
        return
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    msgs = _not_yet_taken(self, s, st.get(s.key, {}), mids, earlier)
    if not msgs:
        return
    rec = st.setdefault(s.key, {})
    if not _can_type(self, s, st, rec, msgs):
        return
    msgs = _offered(self, rec, mids, earlier)
    if not msgs:
        return
    transport, selected, text, first_mail = seat_transport(self, s, rec, msgs)
    if transport is None or not _screen_takes_text(self, s, rec, first_mail):
        return
    typed_at = self.clock.now()
    typed, submitted = _hand_over(self, s, rec, msgs, transport, text)
    if not typed:
        return
    if first_mail:
        rec["first_mail_typed"] = selected[0]["id"]
    _record_typed(self, s, rec, selected, text, submitted, typed_at)

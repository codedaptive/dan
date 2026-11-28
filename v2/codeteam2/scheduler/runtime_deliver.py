"""Runtime.deliver: one prompt carrying a session's waiting messages."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..store import RUNTIME
from ..team import Session
from ..transport import Refused


def deliver(self, s: Session, mids, st):
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    msgs = [m for m in (self.store.get(x) for x in mids) if m]
    if not msgs:
        return
    if self.screen_hold(s, st, esc_ok=True, leave_view=True):
        # Someone types into it, or it shows a subagent's view (screen_hold sends the next key of the walk back
        # to main when its agent list shows main and its input box holds no draft): the mail stays queued and is
        # tried next tick.
        return
    try:
        self.transport.deliver(s.agent, self.message_text(s, msgs))
    except Refused as e:
        for m in msgs:
            self.store.mark(m["id"], "held", e.code)
        self.log(f"deliver {', '.join('#%d' % m['id'] for m in msgs)} to {s.display}: held ({e.code}) until "
                 f"something changes for it")
        return
    for m in msgs:
        self.store.mark(m["id"], "delivered")
    rec = st.setdefault(s.key, {})
    rec.update({"delivered_at": _pkg.ts(), "awaiting_turn": True, "last_mids": [m["id"] for m in msgs],
                "last_mid": None, "delivered_seq": rec.get("seq"),
                "compacting": msgs[0]["kind"] == RUNTIME and msgs[0]["body"].startswith("/compact")})
    if msgs[0]["kind"] == RUNTIME and msgs[0]["body"] == "/clear":
        rec["cleared_at"] = rec["delivered_at"]     # its session may go on in a new transcript: follow_clear
    self.log(f"deliver {', '.join('#%d %s' % (m['id'], m['kind']) for m in msgs)} to {s.display}")

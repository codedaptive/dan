"""Runtime.deliver: one prompt carrying a session's waiting messages."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (test_v2.py, integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..store import RUNTIME
from ..team import CODETEAM2, Session
from ..transport import Refused
from .prompt_header import prompt_header


def message_text(self, s: Session, msgs):
    """The prompt for one runtime command (typed as is) or for one or more messages."""
    if isinstance(msgs, dict) or hasattr(msgs, "keys"):
        msgs = [msgs]
    if msgs[0]["kind"] == RUNTIME:
        return msgs[0]["body"]
    senders = {m["sender"] for m in msgs}
    to = senders.pop() if len(senders) == 1 else "<to>"
    say = f"{CODETEAM2} say {self.team.t.manifest} general {s.display} ANSWER {to}"
    parts = [f"{prompt_header(m)}\n{m['body']}" for m in msgs]
    head = "[codeteam] " + ("" if len(msgs) == 1 else f"{len(msgs)} messages for you, oldest first:\n\n")
    return head + "\n\n".join(parts) + f"\n(Reply or report with: {say} \"<text>\")"


def deliver(self, s: Session, mids, st):
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    msgs = [m for m in (self.store.get(x) for x in mids) if m]
    if not msgs:
        return
    if self.screen_hold(s, st, esc_ok=True):
        return                  # someone types into it, or it shows a subagent's view: stays queued, tried next tick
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
    self.log(f"deliver {', '.join('#%d %s' % (m['id'], m['kind']) for m in msgs)} to {s.display}")

"""Runtime.redeliver: a prompt that started no turn, put back or held."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (test_v2.py, integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..store import FLAG_NO_TURN_NOTED
from ..team import Session
from .transcript_state import transcript_state


def redeliver(self, s: Session, mids, st):
    """The prompt started no turn: put its messages back, or after 3 prompts hold them. Holding starts the
    session's no-turn episode (rec["no_turn"]; DECISIONS 106): its mail waits, none is delivered to it, until
    something changes for it (see tick). The orchestrator gets ONE NOTE naming the messages newly held
    (those without the row's FLAG_NO_TURN_NOTED bit, so a message is named once across releases and loop
    restarts) and Bob ONE herdr notice; an episode of messages all named before is silent. A message no
    longer delivered (a person dropped it while it awaited its turn) is left as it is: the state file this
    reads can be older than the drop, and each write applies only while the row is still delivered, so a
    drop landing between the read and the write holds too."""
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    rec = st.setdefault(s.key, {})
    rec.update({"awaiting_turn": False, "last_mid": None, "last_mids": []})
    held, named = [], []
    for mid in mids:
        m = self.store.get(mid)
        if not m or m["state"] != "delivered":
            continue
        if m["attempts"] >= 3:
            if not self.store.mark(mid, "held", "no turn after 3 prompts", flags=FLAG_NO_TURN_NOTED,
                                   only_from="delivered"):
                continue
            held.append(mid)
            if not m["flags"] & FLAG_NO_TURN_NOTED:
                named.append(f"#{mid} ({m['kind']} from {m['sender']})")
            continue
        if self.store.mark(mid, "queued", "prompt started no turn; put back", only_from="delivered"):
            self.log(f"#{mid} to {s.display}: prompt started no turn; put back")
    if not held:
        return
    # The episode is recorded before anything is posted: a post that raises leaves the mail waiting, not
    # prompted again next tick.
    p = self.transcript(rec)
    rec["no_turn"] = {"seq": rec.get("seq"), "prompt": transcript_state(p)[1] if p else None, "since": _pkg.ts()}
    self.log(f"{s.display}: no turn after 3 prompts; held {', '.join('#%d' % m for m in held)} until something "
             f"changes for it (no-turn episode, DECISIONS 106)")
    if not named:
        return
    what = (f"three prompts started no turn; its mail waits until something changes for it. "
            f"Look at its pane: herdr agent read {s.agent}.")
    if s.key != "orc":
        self.store.add("general", "codeteam", "NOTE", self.team.t.orc_name(), "orc",
                       f"codeteam could not get {', '.join(named)} to {s.display}: {what}")
    self.herdr.notify(f"codeteam {self.team.product}: {s.display} takes no turn",
                      f"{s.display}: {what} Held: {', '.join(named)}.")

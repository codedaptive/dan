"""Runtime.redeliver: a prompt that started no turn, put back or held."""
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.mail import FLAG_NO_TURN_NOTED
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED

from .transcript_state import transcript_state


def _put_back_or_hold(self, s: Session, m: dict, first: int | None) -> bool:
    """True when this call held m; otherwise a message with prompts left goes back in the queue."""
    mid = m["id"]
    if mid == first or m["attempts"] >= 3:
        why = "typed first mail started no turn" if mid == first else "no turn after 3 prompts"
        return bool(self.store.mark(mid, "held", why, flags=FLAG_NO_TURN_NOTED, only_from="delivered"))
    if self.store.mark(mid, "queued", "prompt started no turn; put back", only_from="delivered"):
        self.log(f"#{mid} to {s.display}: prompt started no turn; put back")
    return False


def _tell(self, s: Session, named: list, why: str):
    """One NOTE to the orchestrator (none about itself) and one herdr notice naming the messages."""
    what = f"{why}. Look at its pane: herdr agent read {s.agent}."
    if s.key != "orc":
        self.store.add("general", NEW_STORED.sender, "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                       f"codeteam could not get {', '.join(named)} to {s.display}: {what}")
    self.herdr.notify(f"codeteam {self.team.product}: {s.display} takes no turn",
                      f"{s.display}: {what} Held: {', '.join(named)}.")


def redeliver(self, s: Session, mids, st):
    """The prompt started no turn: put its messages back, or after 3 prompts hold them (a Codex seat's
    typed first mail, rec["first_mail_typed"], is held at once: it is not typed again). Holding starts the
    session's no-turn episode (rec["no_turn"]): its mail waits, none is delivered to it, until
    something changes for it (see tick). The orchestrator gets ONE NOTE naming the messages newly held
    (those without the row's FLAG_NO_TURN_NOTED bit, so a message is named once across releases and loop
    restarts) and Bob ONE herdr notice; an episode of messages all named before is silent. A message no
    longer delivered (a person dropped it while it awaited its turn) is left as it is: the state file this
    reads can be older than the drop, and each write applies only while the row is still delivered, so a
    drop landing between the read and the write holds too."""
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    rec = st.setdefault(s.key, {})
    rec.update({"awaiting_turn": False, "last_mid": None, "last_mids": []})
    typed = rec.get("first_mail_typed")
    first = None if typed is True else typed
    held, named = [], []
    for mid in mids:
        m = self.store.get(mid)
        if not m or m["state"] != "delivered" or not _put_back_or_hold(self, s, m, first):
            continue
        held.append(mid)
        if not m["flags"] & FLAG_NO_TURN_NOTED:
            named.append(f"#{mid} ({m['kind']} from {m['sender']})")
    if not held:
        return
    p = self.transcript(rec)
    rec["no_turn"] = {"seq": rec.get("seq"), "prompt": transcript_state(self.files, p)[1] if p else None, "since": self.clock.now()}
    cause, why = (("the typed first mail started no turn",
                   "the first mail typed into its pane started no turn; it is not typed again, and its mail waits "
                   "until Codex has a thread for this seat") if first in held else
                  ("no turn after 3 prompts",
                   "three prompts started no turn; its mail waits until something changes for it"))
    self.log(f"{s.display}: {cause}; held {', '.join('#%d' % m for m in held)} until something "
             f"changes for it (no-turn episode)")
    if named:
        _tell(self, s, named, why)

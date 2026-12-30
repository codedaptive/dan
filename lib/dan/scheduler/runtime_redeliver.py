"""Runtime.redeliver: a prompt that started no turn, put back or held."""
from dan.manifest.seats import seat_name
from dan.model.mail import FLAG_NO_TURN_NOTED
from dan.model.team import Session

from .recovery_no_turn import recovery_no_turn
from .refresh_in_progress import tracked_recovery
from .transcript_state import transcript_state


def _episode(self, rec: dict) -> dict:
    """Keep any recovery causes when ordinary redelivery opens a hold."""
    if "recovery" in (kept := rec.get("no_turn") or {}):
        return kept | {"ordinary": True}
    p = self.transcript(rec)
    return {"seq": rec.get("seq"), "prompt": transcript_state(self.files, p)[1] if p else None,
            "since": self.clock.now()}


def _hold_typed(self, s: Session, rec: dict, mids: tuple) -> set:
    """The mids hc typed into a Codex pane. One still delivered opens the seat's no-turn episode, logged once.
    Its row stays delivered, because a held row is released and typed again."""
    typed = {entry["mid"] for entry in rec.get("deliveries", ()) if entry.get("path") == "hc"}.intersection(mids)
    unanswered = [f"#{mid}" for mid in sorted(typed)
                  if (m := self.store.get(mid)) and m["state"] == "delivered"]
    if unanswered and not rec.get("no_turn"):
        rec["no_turn"] = _episode(self, rec)
        self.log(f"fault: {s.display}: no turn from {', '.join(unanswered)} typed through hc; not typed again, "
                 "and its mail waits until something changes for it")
    return typed


def _fence_recovery(self, key: str, rec: dict, mids: tuple) -> tuple:
    """A tracked recovery line that started no turn is neither put back nor held: it opens the compaction
    episode and stays delivered. Returns the other mids."""
    if not tracked_recovery(self, rec) or (line := rec["refresh_mids"][-1]) not in mids:
        return mids
    recovery_no_turn(self, key, rec, "compaction",
                     f"no turn from recovery line #{line} after compaction; not typed again, and its mail waits",
                     self.clock.now())
    return tuple(mid for mid in mids if mid != line)


def redeliver(self, s: Session, mids, st):
    """The prompt started no turn: put its messages back, or after 3 prompts hold them. Holding starts the
    session's no-turn episode (rec["no_turn"]): its mail waits, none is delivered to it, until
    something changes for it (see tick). The orchestrator gets ONE NOTE naming the messages newly held
    (those without the row's FLAG_NO_TURN_NOTED bit, so a message is named once across releases and loop
    restarts) and Bob ONE herdr notice; an episode of messages all named before is silent. A message no
    longer delivered (a person dropped it while it awaited its turn) is left as it is: the state file this
    reads can be older than the drop, and each write applies only while the row is still delivered, so a
    drop landing between the read and the write holds too.
    A message hc typed into a Codex pane is never put back or held: see _hold_typed."""
    mids = (mids,) if isinstance(mids, int) else tuple(mids)
    rec = st.setdefault(s.key, {})
    rec.update({"awaiting_turn": False, "last_mid": None, "last_mids": []})
    mids = _fence_recovery(self, s.key, rec, mids)
    typed = _hold_typed(self, s, rec, mids)
    held, named = [], []
    for mid in (mid for mid in mids if mid not in typed):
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
    rec["no_turn"] = _episode(self, rec)
    self.log(f"{s.display}: no turn after 3 prompts; held {', '.join('#%d' % m for m in held)} until something "
             f"changes for it (no-turn episode)")
    if not named:
        return
    what = (f"three prompts started no turn; its mail waits until something changes for it. "
            f"Look at its pane: herdr agent read {s.agent}.")
    if s.key != "orc":
        self.store.add("general", "codeteam", "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                       f"codeteam could not get {', '.join(named)} to {s.display}: {what}")
    self.herdr.notify(f"codeteam {self.team.product}: {s.display} takes no turn",
                      f"{s.display}: {what} Held: {', '.join(named)}.")

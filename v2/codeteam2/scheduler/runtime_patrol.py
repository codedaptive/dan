"""Runtime.patrol: v1's and v5's patrol checks, their new findings sent to the orchestrator."""
from .. import patrol as patrol_mod
from ..patrol.review_requests import review_requests
from ..patrol.review_waits import review_waits
from ..patrol_text import patrol_text


def _review_requests(self, meta, now):
    """A REQUEST to each reviewer whose Stage 3 reviews wait, the first time and as the oldest passes each of
    STEPS_H (patrol/review_requests.py). What was sent is kept in meta["review_requests"]: meta is the state's
    "_patrol", saved every tick. A reviewer with no session is logged, and its record still advances."""
    try:
        waits = review_waits(self.team.t.root / "land", now, self.team.manifest)
        due, meta["review_requests"] = review_requests(waits, meta.get("review_requests", {}))
        for row in due:
            s = self.team.session(row["reviewer"])
            if not s:
                self.log(f"patrol: no session for reviewer {row['reviewer']}; waiting reviews not sent")
                continue
            self.store.add("general", "codeteam", "REQUEST", s.display, s.key, row["line"])
            self.log(f"patrol: waiting reviews sent to {s.display}")
    except Exception as e:      # a patrol must never stop the loop
        self.log(f"patrol review requests skipped: {type(e).__name__}: {e}")


def patrol(self, status, st, now):
    """v1's patrol checks (idle or asleep lanes with queued requests, dead leads, serial leads, branches outside
    the rule) and v5's (stalled work orders, waiting reviews, a team idle with open work, a landing refusal in the
    queue runner's log), plus v2's own (absent lanes with mail waiting, requests not taken up), every patrol_min.
    New findings of stopped work wake the orchestrator; the rest, waiting reviews among them, ride along with its
    next prompt (decision 44). A reviewer with reviews waiting gets a REQUEST the first time and as the oldest
    passes 4, 8, 16 and 32 h. A dead lead and a team idle with open work tell Bob as well."""
    every = getattr(self.team, "patrol_min", 0)
    if not every:
        return
    meta = st.setdefault("_patrol", {})
    if now - (meta.get("at") or 0) < every * 60:
        return
    meta["at"] = now
    try:
        lines = patrol_mod.findings(self.team, status, st, self.store, now)
    except Exception as e:      # a patrol must never stop the loop
        self.log(f"patrol skipped: {type(e).__name__}: {e}")
        return
    new = patrol_mod.record(self.team.dir / "patrol.json", lines, now)
    _review_requests(self, meta, now)
    if not new:
        return
    # Work that has stopped wakes the orchestrator (Bob, 2026-11-09: "yes wake it"); the rest still rides along
    # with its next prompt (decision 44).
    wake = [x for x in new if any(w in x for w in patrol_mod.WAKES)]
    rest = [x for x in new if x not in wake]
    if wake:
        self.store.add("general", "codeteam", "REQUEST", self.team.t.orc_name(), "orc",
                       "PATROL (codeteam): work has stopped and nothing is waking it. Act on each line now. "
                       + " | ".join(wake[:12])
                       + (f" | and {len(wake) - 12} more: {self.team.dir / 'patrol.json'}" if len(wake) > 12 else ""))
        self.log(f"patrol: {len(wake)} finding(s) of stopped work sent to the orchestrator now")
    if rest:
        self.store.add("general", "codeteam", "REQUEST", self.team.t.orc_name(), "orc",
                       patrol_text(self.team.t) + " | ".join(rest), ride=True)
        self.log(f"patrol: {len(rest)} new finding(s), riding along with the orchestrator's next prompt")
    dead = [x for x in new if "DEAD LEAD" in x]
    if dead:
        self.herdr.notify(f"codeteam {self.team.product}: a request lead died", "; ".join(dead)[:300])
    # The orchestrator may be the stuck session, so Bob hears of a whole team stopped too (Q-stall-alarm (a), D516).
    idle = [x for x in new if x.startswith("TEAM IDLE WITH WORK")]
    if idle:
        self.herdr.notify(f"codeteam {self.team.product}: the team is idle with open work", idle[0][:300])

"""Runtime.patrol: v1's and v5's patrol checks, their new findings sent to the orchestrator, and the milestone
summary riding along to the designers."""
from dan.lists.reports import milestone_lines
from dan.manifest.checkpoint_remote_reason import checkpoint_remote_reason
from dan.manifest.mirror_on import mirror_on
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.patrol_text import patrol_text
from dan.paths.new_stored_names import NEW_STORED
from dan.patrol.findings import findings
from dan.patrol.record import record
from dan.patrol.review_waits import review_waits
from dan.patrol.save_push_on import save_push_on
from dan.policy.review_requests import review_requests
from dan.team.seat_list_ids import seat_list_ids
from dan.team.task_list_env import milestones_list_id

from .patrol_notify import patrol_notify
from .patrol_wakes import patrol_wakes


def _review_requests(self, meta, now):
    """A REQUEST to each reviewer whose Stage 3 reviews wait, the first time and as the oldest passes each of
    STEPS_H (patrol/review_requests.py). What was sent is kept in meta["review_requests"]: meta is the state's
    "_patrol", saved every tick. A reviewer with no session is logged, and its record still advances."""
    try:
        waits = review_waits(self.files, self.team.data.root / "land", now, self.team.manifest)
        due, meta["review_requests"] = review_requests(waits, meta.get("review_requests", {}))
        for row in due:
            s = self.team.session(row["reviewer"])
            if not s:
                self.log(f"patrol: no session for reviewer {row['reviewer']}; waiting reviews not sent")
                continue
            self.store.add("general", NEW_STORED.sender, "REQUEST", s.display, s.key, row["line"])
            self.log(f"patrol: waiting reviews sent to {s.display}")
    except Exception as e:      # a patrol must never stop the loop
        self.log(f"patrol review requests skipped: {type(e).__name__}: {e}")


def _milestones(self, meta, now):
    """The milestone summary (lists/milestone_lines.py) riding along to each designer when it differs from the one
    kept in meta["milestones"]; an empty summary is kept and sent to nobody. Designers are the staff sessions whose
    launch list is the milestone list (seat_list_ids); the orchestrator has its own list, <product>-orc."""
    try:
        team = self.team
        lines = milestone_lines(team, now)
        if lines == meta.get("milestones", []):
            return
        meta["milestones"] = lines
        if not lines:
            return
        seats = seat_list_ids(team)
        designers = [s for s in team.sessions() if s.kind == "staff" and s.key != "orc"
                     and seats.get(s.key) == milestones_list_id(team.product)]
        if not designers:
            self.log("patrol: no designer session; milestone summary not sent")
        for s in designers:
            self.store.add("general", NEW_STORED.sender, "NOTE", s.display, s.key,
                           "MILESTONES (codeteam, riding along): " + " | ".join(lines), ride=True)
            self.log(f"patrol: milestone summary riding along to {s.display}")
    except Exception as e:      # a patrol must never stop the loop
        self.log(f"patrol milestones skipped: {type(e).__name__}: {e}")


def _save_at(self, meta, at):
    """Save the round's start time or restore the previous one after a deferral."""
    meta["at"] = at
    try:
        self.team.update_state("_patrol", {"at": at})
    except Exception as e:
        self.log(f"patrol: early save failed: {type(e).__name__}: {e}")


def patrol(self, status, st, now) -> None:
    """v1's patrol checks (idle or asleep lanes with queued requests, dead leads (by their own records), blocked, retry-wait, quiet, handed-back and not-found leads, serial leads, branches outside
    the rule) and v5's (stalled work orders, requests rebased 3 or more times, alive leads started over 4 h ago, waiting reviews, a team idle with open work, a landing refusal in the
    queue runner's log), plus v2's own (absent lanes with mail waiting, requests not taken up), every patrol_min.
    New findings of stopped work wake the orchestrator (patrol_wakes splits them); the rest, waiting reviews among them, ride along with its
    next prompt (decision 44). A reviewer with reviews waiting gets a REQUEST the first time and as the oldest
    passes 4, 8, 16 and 32 h. A dead lead and a team idle with open work tell Bob as well. A team with
    `[v2] status_lists` on also sends its task lists' "LISTS: " exception lines, which only ride along (once when first seen, again only after one clears and returns), never wake,
    and each designer gets the milestone summary riding along when it changes. A deferred transcript read
    postpones the round until the next tick."""
    every = getattr(self.team, "patrol_min", 0)
    if not every:
        return
    meta = st.setdefault("_patrol", {})
    earlier = meta.get("at")
    if now - (earlier or 0) < every * 60:
        return
    _save_at(self, meta, now)
    try:
        lines = findings(self.ports, self.team, status, st, self.store, now, self.log, self.transcript_reads)
    except Exception as e:
        self.log(f"patrol skipped: {type(e).__name__}: {e}")
        return
    if lines is None:
        _save_at(self, meta, earlier)
        self.log("patrol: a transcript read was deferred; the round runs again next tick")
        return
    new = record(self.files, self.clock, self.team.dir / "patrol.json", lines, now)
    _review_requests(self, meta, now)
    _milestones(self, meta, now)
    if not new:
        return
    wake, rest = patrol_wakes(new)
    if wake:
        self.store.add("general", NEW_STORED.sender, "REQUEST", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                       "PATROL (codeteam): work has stopped and nothing is waking it. Act on each line now. "
                       + " | ".join(wake[:12])
                       + (f" | and {len(wake) - 12} more: {self.team.dir / 'patrol.json'}" if len(wake) > 12 else ""))
        self.log(f"patrol: {len(wake)} finding(s) of stopped work sent to the orchestrator now")
    if rest:
        heads_remote, reason = checkpoint_remote_reason(self.team.data.manifest)
        self.store.add("general", NEW_STORED.sender, "REQUEST", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                       patrol_text("none" if reason else heads_remote,
                                   mirror_on=mirror_on(self.team.data.manifest, save_push=save_push_on(self.team)),
                                   mirror_min=self.team.mirror_min)
                       + " | ".join(rest), ride=True)
        self.log(f"patrol: {len(rest)} new finding(s), riding along with the orchestrator's next prompt")
    patrol_notify(self, new)

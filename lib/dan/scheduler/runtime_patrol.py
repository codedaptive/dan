"""Runtime.patrol: v1's and v5's patrol checks, their new findings sent to the orchestrator, and the milestone
summary riding along to the designers."""
from pathlib import Path

from dan.lists.reports import milestone_lines
from dan.manifest.seats import seat_name
from dan.model.patrol import TEXT
from dan.patrol.findings import findings
from dan.patrol.layout_drift_report import layout_drift_report
from dan.patrol.record import record
from dan.patrol.review_waits import review_waits
from dan.policy.review_requests import review_requests
from dan.policy.unanswered_requests import DAY_S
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
            self.store.add("general", "codeteam", "REQUEST", s.display, s.key, row["line"])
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
            self.store.add("general", "codeteam", "NOTE", s.display, s.key,
                           "MILESTONES (codeteam, riding along): " + " | ".join(lines), ride=True)
            self.log(f"patrol: milestone summary riding along to {s.display}")
    except Exception as e:      # a patrol must never stop the loop
        self.log(f"patrol milestones skipped: {type(e).__name__}: {e}")


def _layout_drift(self, meta, now):
    """Replace the daily layout report and notify the orchestrator only when it lists drift."""
    try:
        if now - meta.get("layout_drift_at", 0) < DAY_S:
            return
        t = self.ports.ledger.patrol_team(self.team)
        report = t.ledger("orc") / "reports" / "layout-drift.md"
        worktrees = {name: self.team.data.root / "zwt" / name for name in self.team.team_json()["lanes"]}
        lines = layout_drift_report(self.ports.files, self.ports.git, Path(t.repo), t.base, worktrees, report)
        meta["layout_drift_at"] = now
        if lines:
            self.store.add("general", "codeteam", "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                           f"LAYOUT DRIFT (codeteam, riding along): {len(lines)} line(s) in {report}", ride=True)
            self.log(f"patrol: {len(lines)} layout drift line(s) riding along to the orchestrator")
    except Exception as e:
        self.log(f"patrol layout drift skipped: {type(e).__name__}: {e}")


def patrol(self, status, st, now):
    """v1's patrol checks (idle or asleep lanes with queued requests, dead leads (by their own records), blocked, retry-wait, quiet, handed-back and not-found leads, serial leads, branches outside
    the rule) and v5's (stalled work orders, waiting reviews, a team idle with open work, a landing refusal in the
    queue runner's log), plus v2's own (absent lanes with mail waiting, requests not taken up), every patrol_min.
    New findings of stopped work wake the orchestrator (patrol_wakes splits them); the rest, waiting reviews among them, ride along with its
    next prompt (decision 44). A reviewer with reviews waiting gets a REQUEST the first time and as the oldest
    passes 4, 8, 16 and 32 h. A dead lead and a team idle with open work tell Bob as well. A team with
    `[v2] status_lists` on also sends its task lists' "LISTS: " exception lines, which only ride along (once when first seen, again only after one clears and returns), never wake,
    and each designer gets the milestone summary riding along when it changes. Layout drift is reported daily."""
    every = getattr(self.team, "patrol_min", 0)
    if not every:
        return
    meta = st.setdefault("_patrol", {})
    if now - (meta.get("at") or 0) < every * 60:
        return
    meta["at"] = now
    try:
        lines = findings(self.ports, self.team, status, st, self.store, now, self.log)
    except Exception as e:
        self.log(f"patrol skipped: {type(e).__name__}: {e}")
        return
    new = record(self.files, self.clock, self.team.dir / "patrol.json", lines, now)
    _review_requests(self, meta, now)
    _milestones(self, meta, now)
    _layout_drift(self, meta, now)
    if not new:
        return
    wake, rest = patrol_wakes(new)
    if wake:
        self.store.add("general", "codeteam", "REQUEST", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                       "PATROL (codeteam): work has stopped and nothing is waking it. Act on each line now. "
                       + " | ".join(wake[:12])
                       + (f" | and {len(wake) - 12} more: {self.team.dir / 'patrol.json'}" if len(wake) > 12 else ""))
        self.log(f"patrol: {len(wake)} finding(s) of stopped work sent to the orchestrator now")
    if rest:
        self.store.add("general", "codeteam", "REQUEST", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                       TEXT + " | ".join(rest), ride=True)
        self.log(f"patrol: {len(rest)} new finding(s), riding along with the orchestrator's next prompt")
    patrol_notify(self, new)

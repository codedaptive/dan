"""Patrol evidence, instructions, thresholds and the finding kinds that wake a lane."""
import re
from dataclasses import dataclass

from dan.model.wake_list import wake_list

LeadState = tuple[str, str, str, str]  # agent id, kind, detail, timestamp


@dataclass(frozen=True)
class LaneStates:
    rows: list[list[str]]
    active: list[str]
    dead: list[str]
    parked: int
    queued: list[str]
    states: dict[str, list[LeadState]]


@dataclass(frozen=True)
class BranchLeftovers:
    local: list[str]
    remote: list[str]
    unmirrored: list[str]


LEAD_IN = "PATROL (codeteam, riding along): "
WAKES = ("STALLED WORK ORDER", "ASLEEP WITH WORK", "IDLE WITH WORK", "DEAD LEAD",
         "TEAM IDLE WITH WORK", "SQUASH HELD",
         "LANDING REFUSED", "STALLED WAIT", "ABSENT WITH MAIL", "NOT TAKEN UP")
ROUTING = ("act on each line. A line marked HELD ON PURPOSE is information only "
           "and needs no action. IDLE WITH WORK or ASLEEP WITH WORK: send that lane "
           "its next queued request. DEAD LEAD: its records show the lead ended; tell the lane to start a new one in the "
           "same folder from what that folder holds and the order. BLOCKED LEAD: the lead is alive and waits on a "
           "command, a build-queue job or a helper of its own; start no new lead in that folder (it would overwrite "
           "the working copy). LEAD IN RETRY WAIT: the lead is alive, waiting out an API retry; start no new lead in "
           "that folder. QUIET LEAD: its records do not show the lead ended; start no new lead in that folder. "
           "HANDED BACK LEAD: the lead finished; the lane takes up its hand-back. LEAD NOT FOUND: ask the lane whether "
           "that row's lead still runs. SERIAL: tell the lane to start a lead now for every queued request. "
           "REBASED: a request the join moved 3 or more times; ask its lane why it keeps moving and whether to land it "
           "now. OLD LEAD: a lead started over 4 h ago; ask its lane whether it is stuck and whether to split its "
           "request. LANDING REFUSED: the landing queue is stopped because integration or base moved outside "
           "codeteam-land; put the refs back at their recorded positions or run accept-positions. BRANCHES: "
           "find whose they are; finished work's branches go (here and on GitHub). "
           + wake_list(WAKES) + "Lines: ")
TEXT = LEAD_IN + ROUTING

PATROL_IDLE_MIN = 20       # a coordinator quiet this long with open work is idle with work
PATROL_DEAD_MIN = 60       # read by v2's loop (open_work_order_leads, lane_lines), not by v1's patrol

# On every team, a ledger row whose stage starts with one of these words waits on something outside the lane (a
# decision, a promote, a landing). Nothing clears such a wait by itself (it is not a push-up await), and what ends it
# reaches the lane as mail, which stages the row again; the patrol judges no lead on such a row (Orc-Moot #3978,
# 2026-11-12: a 'blocked-guard' row waiting for Bob showed as DEAD LEAD, and so IDLE WITH WORK, every patrol
# round). A row whose lead has handed back ('handed-back', 'accepted') waits on its coordinator, not on a lead
# (Orc-Moot #3996: a --with set member waiting for the rest of its set); a coordinator idle on it is STALLED WORK
# ORDER's to report; STALLED WORK ORDER skips a row staged this way (staged_trees), and STALLED WAIT reports an idle
# target named by a waiter only when its tree is not staged, held or queued. A stage starting 'waits for' starts with
# 'waits', so _row_waits skips it by this pattern.
WAIT_STAGE = re.compile(r"(blocked|waits|waiting|held|handed|accepted)\b", re.I)

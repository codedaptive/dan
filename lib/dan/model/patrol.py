"""Patrol evidence, instructions, thresholds and the finding kinds that wake a lane."""
import re
from dataclasses import dataclass

from dan.model.without_credentials import without_credentials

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


BACKUP_PREFIX = "refs/backup/"


def branch_lines(leftovers: BranchLeftovers, *, heads_remote: str | None, mirror_remote: str | None,
                 lane_prefix: str, integration: str) -> list[str]:
    """One line each for the branches outside the rule on the heads remote, those on the backup mirror and the legacy
    lane mirrors; a group with no entries gives no line. Each line names at most six entries. The integration branch
    is left out, except that an unmirrored one stays in the not-mirrored count."""
    mirrors = BACKUP_PREFIX + lane_prefix
    integration_names = (integration, BACKUP_PREFIX + integration)
    local = [b for b in leftovers.local if b not in integration_names]
    remote = [b for b in leftovers.remote if b not in integration_names]
    legacy = [b for b in remote if b.startswith(mirrors)]
    backup = [b for b in remote if b.startswith(BACKUP_PREFIX) and not b.startswith(mirrors)]
    heads = [b for b in remote if not b.startswith(BACKUP_PREFIX)]
    rest = local + heads + leftovers.unmirrored
    lines = []
    if rest:
        lines.append(f"BRANCHES: {len(local)} here and {len(heads)} on {without_credentials(heads_remote or 'origin')} "
                     f"outside the rule, {len(leftovers.unmirrored)} not mirrored (codeteam branch-audit lists them): "
                     + ", ".join(rest[:6]))
    if backup:
        lines.append(f"BRANCHES: {len(backup)} on {without_credentials(mirror_remote or 'the backup mirror')} "
                     "outside the rule (codeteam branch-audit lists them): " + ", ".join(backup[:6]))
    if legacy:
        lines.append(f"BRANCHES (legacy lane mirrors): {len(legacy)} {mirrors}* copies from before v5.5, "
                     "kept apart from outside the rule: " + ", ".join(legacy[:6]))
    return lines


TEXT = ("PATROL (codeteam, riding along): act on each line. A line marked HELD ON PURPOSE is information only and "
        "needs no action. IDLE WITH WORK or ASLEEP WITH WORK: send that lane "
        "its next queued request. DEAD LEAD: its records show the lead ended; tell the lane to start a new one in the "
        "same folder from what that folder holds and the order. BLOCKED LEAD: the lead is alive and waits on a "
        "command, a build-queue job or a helper of its own; start no new lead in that folder (it would overwrite "
        "the working copy). LEAD IN RETRY WAIT: the lead is alive, waiting out an API retry; start no new lead in "
        "that folder. QUIET LEAD: its records do not show the lead ended; start no new lead in that folder. "
        "HANDED BACK LEAD: the lead finished; the lane takes up its hand-back. LEAD NOT FOUND: ask the lane whether "
        "that row's lead still runs. SERIAL: tell the lane to start a lead now for every queued request. REBASED: "
        "a request the join moved 3 or more times; ask its lane why it keeps moving and whether to land it now. "
        "OLD LEAD: a lead started over 4 h ago; ask its lane whether it is stuck and whether to split its request. "
        "BRANCHES: find whose they are; finished work's branches go (here and on GitHub); live work's are copied "
        "hourly to refs/backup/* on the backup mirror, never pushed to its branches. Lines: ")

WAKES = ("STALLED WORK ORDER", "ASLEEP WITH WORK", "IDLE WITH WORK", "DEAD LEAD",
         "TEAM IDLE WITH WORK", "SQUASH HELD",
         "LANDING REFUSED", "STALLED WAIT", "ABSENT WITH MAIL", "NOT TAKEN UP")  # findings that wake the orchestrator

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

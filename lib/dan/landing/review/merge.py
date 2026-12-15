"""Merge for landing reviews."""
import json
import sys
from pathlib import Path

from dan.landing.comment_only.entries import (
    entry_members,
    landing_message,
    merge_chain,
    overlapping,
    recheck_row,
)
from dan.landing.landing.workspace import integration_holders, move_landing
from dan.landing.queue.entries import entry_current, set_aside_entry
from dan.landing.queue.followups import zone_session
from dan.landing.shared.commands import REFUSED, die, git, now, out
from dan.ports.landing import LandingPorts

from .bookkeeping import landing_bookkeeping, record_landing_members
from .conflicts import conflicting_landings, intervening_landings, landing_conflict


def merge_landing_member(team, base: str, old: str, rec: dict, tip: str, *, ports: LandingPorts) -> tuple[str | None, list[str]]:
    merged = git(ports, team.repo, "merge-tree", "--write-tree", "--name-only", old, tip, check=False)
    if merged.returncode == 1:
        # merge-tree separates the tree and conflict paths from its explanatory messages with a blank line.
        return None, merged.stdout.split("\n\n", 1)[0].splitlines()[1:]
    if merged.returncode:
        die(ports, f"merge-tree failed: {merged.stdout}{merged.stderr}", 1)
    env = ports.child_env(GIT_AUTHOR_NAME="codeteam-land", GIT_COMMITTER_NAME="codeteam-land",
               GIT_AUTHOR_EMAIL="codeteam@local", GIT_COMMITTER_EMAIL="codeteam@local")
    commit = git(ports, team.repo, "commit-tree", merged.stdout.splitlines()[0], "-p", old, "-p", tip, "-m",
                 landing_message(rec["wo"], rec["zone"], out(ports, team.repo, "log", "--format=%s",
                                 f"{base}..{tip}")), env=env).stdout.strip()
    return commit, []


def landing_recheck(team, entry: dict, old: str, tip: str, *, ports: LandingPorts) -> bool:
    landings = intervening_landings(team, entry["base"], old, builds=True, tips=[t for _, t in entry_members(entry)], ports=ports)
    overlaps = overlapping(team.zones, landings, entry["zones"], team.c("docs_only_suffixes", [".md"]))
    if not overlaps:
        return False
    row = recheck_row(tip, entry["wo"], overlaps, entry["zones"], now(ports))
    row["files"] = out(ports, team.repo, "diff", "--name-only", old, tip).splitlines()    # the test roots it changed
    if len(entry_members(entry)) > 1:
        row["set"] = [wo for wo, _ in entry_members(entry)]
    ports.files.append(team.dir / "recheck.jsonl", json.dumps(row) + "\n")
    return True


def land_entry(team, p: Path, *, ports: LandingPorts) -> int:
    """Stage 4 under Lock: merge reviewed members, compare-and-move landing once, then record and clean up. An entry
    whose members' branches moved past their queued tips is held and REFUSED before any merge (merging the queued
    tips would leave the later commits unlanded); each moved member's zone gets one NOTE. A branch that moves after
    that check keeps its branch and tree (cleanup_landing)."""
    entry = json.loads(ports.files.read_text(p))
    # advance_queue holds a moved owed entry first; the hold here catches a lone entry and a move during a batch run.
    if ports.lane_entry_refused(p, entry, entry_current,
                          lambda q: set_aside_entry(team, q, "no current Stage 2 or Stage 3 record; "
                                                    "moved to queue-stale", ports=ports),
                          lambda q, e: ports.lane_hold_moved(team, q, e, entry_members(e), zone_session, ports.lane_branch_head)):
        return REFUSED
    members = entry_members(entry)
    recs = {wo: team.wo(wo) for wo, _ in members}
    refusal = ports.v54_orc_refusal(team, [wo for wo, _ in members])
    if refusal:                         # set aside, so advance_queue does not pick the entry again
        set_aside_entry(team, p, refusal, ports=ports)
        print(refusal, file=sys.stderr)
        return REFUSED
    holders = integration_holders(ports, team)
    if any(not team.lab or ports.files.resolve(Path(h)) != team.repo for h in holders):
        die(ports, f"landing or integration is checked out in {', '.join(holders)}; only the landing tool moves them")
    old = out(ports, team.repo, "rev-parse", f"refs/heads/{team.landing}")
    commits, files, conflict = merge_chain(old, members,
        lambda cur, wo, tip: merge_landing_member(team, entry["base"], cur, recs[wo], tip, ports=ports))
    if conflict is not None:
        # merge_chain merged the members before the conflicting one without moving any branch: name those that
        # share a file.
        before = [wo for wo, _ in members[:[wo for wo, _ in members].index(conflict)]
                  if set(files) & set(recs[wo].get("files", []))]
        return landing_conflict(team, p, list(recs.values()), files, conflict,
                                conflicting_landings(team, entry["base"], old, files, [dict(members)[conflict]], ports=ports)
                                + before, ports=ports)
    if not move_landing(ports, team, commits[-1][1], old):
        return REFUSED
    ports.files.remove(p)                          # landing moved: cleanup errors must not queue these tips again
    recheck = landing_recheck(team, entry, old, commits[-1][1], ports=ports)
    rows = record_landing_members(team, entry, old, recs, commits, recheck, ports=ports)
    landing_bookkeeping(team, list(recs.values()), rows, ports=ports)
    return 0

"""Conflicts for landing reviews."""
import json
from collections.abc import Iterable
from pathlib import Path

from dan.landing.shared.commands import CONFLICT, git, now, out
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts

from .records import read_landing_rows


def conflicting_landings(team, base: str, old: str, files: list[str],
                         tips: Iterable[str] = (), *, ports: LandingPorts) -> list[str]:
    return [wo for wo, changed in intervening_landings(team, base, old, tips=tips, ports=ports)
            if set(changed).intersection(files)]


def intervening_landings(team, base: str, old: str, builds: bool = False,
                         tips: Iterable[str] = (), *, ports: LandingPorts) -> list[tuple[str, list[str]]]:
    """Landings ancestral to landing but absent from the proven Stage 2 base and the tips can invalidate checked zones.
    builds: leave out a comment-only landing, whose whole diff (merges included) changed no code a build sees (D412).
    A docs-only one stays, and overlapping() drops its documents, so code a merge brought still counts.
    tips: the work orders' tips; a landing already in one was in the tree Stage 2 tested, so it is no overlap (D563)."""
    p = team.dir / "landed.log"
    found = []
    held = (base, *tuple(tips))
    for line in ports.files.read_text(p).splitlines() if ports.files.exists(p) else []:
        row = json.loads(line)
        if builds and str(row.get("no_build", "")).startswith("comment-only"):
            continue
        h = row.get("hash")
        if not h or ports.merged_landing(lambda *a: git(ports, team.repo, *a, check=False), h, held):
            continue
        if git(ports, team.repo, "merge-base", "--is-ancestor", h, old, check=False).returncode:
            continue
        first, last = row["range"].split("..")
        files = out(ports, team.repo, "diff", "--name-only", first, last).splitlines()
        found.extend((wo, files) for wo in row["wos"])
    return found


def landing_conflict(team, p: Path, recs: list[dict], files: list[str], conflicting_wo: str,
                     named_wos: list[str], *, ports: LandingPorts) -> int:
    """Keep the trees and send the set back. named_wos names what conflicting_wo conflicts with; the notice sorts
    it into three kinds and gives each its resolution, in this order: a member of recs (its own set, merged before
    it in this landing, not landed): merge that member's branch into its tree; one without a hashed landed.log row
    (an earlier entry of the same queue-run batch, in its integration run, not landed, may yet bounce): merge the
    branch Stage 4 merges into (landing; in a lab, its integration: the base unless [land].integration names
    another) after it lands; one with a hashed row: merge that branch now, or after a running one lands when one is
    named too. The notice says They are on <landing> already only when every named work order is landed and there
    is one."""
    ports.files.remove(p)
    for rec in recs:
        rec.pop("queued", None)
        team.save_wo(rec)
        bounce = team.dir / "wo" / f"{rec['wo']}.bounce.txt"
        if rec["wo"] == conflicting_wo:
            ports.files.write_text(bounce, "\n".join(files) + "\n")
            text = _conflict_text(team, rec["wo"], files, named_wos, [r["wo"] for r in recs], ports=ports)
        else:
            text = (f"{rec['wo']} did not land: the set was sent back because {conflicting_wo} conflicted. "
                    f"Once {conflicting_wo} is resolved, run land again with the set.")
            ports.files.write_text(bounce, text + "\n")
        team.notify(seat_recipient(team.m, rec["zone"]), "NOTE", text)
    team.log({"time": now(ports), "wos": [rec["wo"] for rec in recs], "result": "conflict",
              "reason": f"conflict in {', '.join(files)}"})
    print(f"{', '.join(rec['wo'] for rec in recs)}: conflict in " + ", ".join(files))
    return CONFLICT


def _conflict_text(team, wo: str, files: list[str], named: list[str], set_wos: list[str], *, ports: LandingPorts) -> str:
    """wo's notice: each work order in named sorted into in its set (in set_wos), landed (a hashed landed.log row)
    or running (neither), with the steps for them (_steps). With none named it says no landed work order
    is recorded and asks for a merge of team.landing now; "already" only when every named one is landed."""
    on_base = {w for row in read_landing_rows(team, ports=ports) if row.get("hash") for w in row.get("wos", [])}
    in_set = [w for w in named if w in set_wos]
    landed = [w for w in named if w not in set_wos and w in on_base]
    running = [w for w in named if w not in set_wos and w not in on_base]
    pull = f"(wo-pull {wo})" if team.lab else f"(wo-pull {wo} --landing)"
    head = f"{wo} did not land: conflict in {', '.join(files)}"
    if not named:
        return (f"{head}; no landed work order that changed these files is recorded: merge {team.landing} now "
                f"{pull}, resolve in the same work order tree and run land again.")
    if landed == named:
        return (f"{head} with landed work orders {', '.join(landed)}. They are on {team.landing} already: merge "
                f"{team.landing if team.lab else 'it'} now {pull}, resolve in the same work order tree and run land "
                "again.")
    return f"{head}; {_kinds(in_set, running, landed)}. {_steps(team, in_set, running, landed, pull)}."


def _kinds(in_set: list[str], running: list[str], landed: list[str]) -> str:
    """What wo conflicts with, one clause per kind present, in-set first."""
    one = len(in_set) == 1
    parts = ([(f"conflicts with {', '.join(in_set)}, {'a member' if one else 'members'} of its own set merged before "
              "it in this landing, not landed")] if in_set else [])
    parts += [f"conflicts with {', '.join(running)}, in its integration run, not landed"] if running else []
    parts += [f"with landed work orders {', '.join(landed)}"] if landed else []
    return "; and ".join(parts)


def _steps(team, in_set: list[str], running: list[str], landed: list[str], pull: str) -> str:
    """The resolution, in-set step first; then one merge of team.landing, after the running ones land or bounce when
    any are named, else now for the landed ones."""
    steps = []
    if in_set:
        branches = f"{in_set[0]}'s branch" if len(in_set) == 1 else f"the branches of {', '.join(in_set)}"
        steps.append(f"resolve the overlap between the set's members (merge {branches} into this work order's tree)")
    if running:
        steps.append(("wait until it lands or bounces; if it lands, " if len(running) == 1 else
                      "wait until they land or bounce; if any lands, ")
                     + f"merge {team.landing} {pull}, resolve in the same work order tree")
    elif landed:
        steps.append(f"merge {team.landing} now {pull}, resolve in the same work order tree")
    text = "; then ".join(steps) + ", and run land again" + (" with the set" if in_set else "")
    return text[0].upper() + text[1:]

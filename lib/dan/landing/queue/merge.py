import sys
from pathlib import Path

from dan.landing.queue.changes import work_order_files
from dan.landing.queue.steps import check_integration, stage2_steps, test_units
from dan.landing.queue.units import current_units, unit_record_steps
from dan.landing.reach.dependencies import reach
from dan.landing.reach.paths import changed_files, touches_zone
from dan.landing.review.history import own_base
from dan.landing.shared.commands import CONFLICT, GATE, git, out
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.testsel.kinds import kinds_by_name


def merge_failure(tree: str | Path, result, *, ports: LandingPorts) -> str:
    """Why a merge in a work order tree failed: its conflicted files, or, when there are none (git refused to start,
    say over a local change), git's own words. tessera #3945: an empty 'conflicts in:' list named nothing."""
    files = out(ports, tree, "diff", "--name-only", "--diff-filter=U")
    if files:
        return f"conflicts in:\n{files}"
    said = "\n".join(f"  {line}" for line in f"{result.stderr or ''}\n{result.stdout or ''}".strip().splitlines()[-12:])
    return f"failed with no conflicted file; git said:\n{said or '  nothing'}"


def put_back_set_merge(rec: dict, *, ports: LandingPorts) -> None:
    """Put a tree that a dead land left on its landing set's merge back on its branch, before this land reads it.
    check_combined_members' finally does that when a land ends, SIGTERM and SIGHUP included, but not after SIGKILL, and
    not when the checkout itself fails: in the 09:00 disk-full window it left server's and sync's trees on their
    merges, and the next land of server was refused for its partner's docs file (Orc-Tessera #4106, D401). Called
    only inside stage_admit, which has refused every live land holding this work order, so no live run owns the
    merge. Only a tree whose HEAD is its branch's tip, or merge commits along the first parent on top of it, with no
    tracked change and no merge under way, is put back; any other state is left as it is."""
    tree, branch = rec.get("tree"), rec.get("branch")
    if not tree or not branch or not ports.files.is_dir(Path(tree)):
        return
    if git(ports, tree, "symbolic-ref", "-q", "HEAD", check=False).returncode == 0:
        return                                          # on a branch: the usual case
    tip = git(ports, tree, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).stdout.strip()
    head = git(ports, tree, "rev-parse", "-q", "--verify", "HEAD", check=False).stdout.strip()
    if not tip or not head:
        return
    if head != tip:
        line = [row.split() for row in
                out(ports, tree, "rev-list", "--first-parent", "--parents", "-n", "100", f"{tip}..{head}").splitlines()]
        if not line or any(len(row) < 3 for row in line) or line[-1][1] != tip:
            return
    if (git(ports, tree, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0
            or out(ports, tree, "status", "--porcelain", "--untracked-files=no")):
        return
    git(ports, tree, "checkout", "-q", branch)
    print(f"{rec['wo']}: its tree was left on a landing set's merge ({head[:10]}) by a land no longer running; "
          f"put back on {branch} ({tip[:10]})", flush=True)


def merge_checked_base(team, rec: dict, base: str, only_docs: str | bool | None, test: bool=True, *, ports: LandingPorts) -> None:
    before = out(ports, rec["tree"], "rev-parse", "HEAD")
    merged = git(ports, rec["tree"], "merge", "--no-edit", base, check=False)
    if merged.returncode:
        print(f"{rec['wo']}: merging {team.integration} {merge_failure(rec['tree'], merged, ports=ports)}\n"
              "Resolve it and commit, then run land again.")
        sys.exit(CONFLICT)
    # With CODETEAM_KINDS_BY_NAME on, Stage 2 runs no unit tests, so the merge reruns none either (D495).
    if not jin2(team.m) and test and not only_docs and not kinds_by_name(getattr(team, "m", {}).get("env", {})):
        # A merge that brings only documents into the zone (a promote's docs stamp rewriting AGENTS.md in a
        # package) reruns nothing, as a docs-only landing runs nothing (Orc-Moot #4378, D490).
        docs = tuple(team.c("docs_only_suffixes", [".md"]))
        merged = [f for f in out(ports, rec["tree"], "diff", "--name-only", before, "HEAD").splitlines()
                  if f and not f.endswith(docs)]
        if touches_zone(team.zones, merged, rec["zone"]):
            test_units(team, rec, files=work_order_files(team, rec, ports=ports), ports=ports)


def merge_set_tips(tree: str | Path, members: list[tuple[dict, str | None]], *, ports: LandingPorts) -> None:
    git(ports, tree, "checkout", "-q", "--detach", members[0][0]["tip"])
    for rec, _ in members[1:]:
        merged = git(ports, tree, "merge", "--no-edit", rec["tip"], check=False)
        if merged.returncode:
            why = merge_failure(tree, merged, ports=ports)
            git(ports, tree, "merge", "--abort", check=False)      # nothing to abort when git refused to start
            print(f"{rec['wo']}: combining the landing set {why}")
            sys.exit(CONFLICT)


def prove_set_units(team, members: list[tuple[dict, str | None]], files: list[str], *, ports: LandingPorts) -> None:
    """A set's unit tests on its merged tips, in the first member's tree, once per zone that has no record there.
    Switch off: every building member's zone: halves that build only together (one zone's code, another's
    Cargo.lock) land as a set (tessera #3835; Bob, Q-52). Switch on: only the zones of members that checked_members
    marked `units_on_merge` (no record at their own tip), with the commands their lead would have run (Bob,
    Q-set-units (a), D547); a member with its own record was taken there and is not run again (D495)."""
    first = members[0][0]
    tree = Path(first["tree"])
    by_name = kinds_by_name(getattr(team, "m", {}).get("env", {}))
    zones = dict.fromkeys(rec["zone"] for rec, docs in members
                          if not docs and (not by_name or rec.get("units_on_merge")))
    for zone in zones:
        if current_units(team, tree, zone, files, ports=ports):
            continue
        if not by_name:
            test_units(team, first, zone, files, ports=ports)
        elif not stage2_steps(team, first, unit_record_steps(team, tree, zone, files, "land", ports=ports), "unit", zone=zone, ports=ports):
            sys.exit(GATE)


def check_combined_members(team, members: list[tuple[dict, str | None]], base: str, *, ports: LandingPorts) -> tuple[list[str], list[str]]:
    first = members[0][0]
    tree = first["tree"]
    is_set = len(members) > 1
    try:
        if is_set:
            merge_set_tips(tree, members, ports=ports)
        own = own_base(team, tree, ports=ports)
        files = changed_files(ports, tree, own)
        if is_set and not jin2(team.m):
            prove_set_units(team, members, files, ports=ports)
        zones = check_integration(team, first, all(docs for _, docs in members), files=files, base=own, ports=ports)
        return zones, reach(ports, team, tree, files, base=own)
    finally:
        if is_set:
            git(ports, tree, "checkout", "-q", first["branch"])

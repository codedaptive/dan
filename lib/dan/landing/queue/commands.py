import json
from pathlib import Path

from dan.landing.folders.guards import refuse_request_folder
from dan.landing.folders.identity import resolve_request
from dan.landing.folders.wrong_branch import WrongBranch
from dan.landing.landing.workspace import Lock
from dan.landing.queue.entries import entry_path
from dan.landing.shared.commands import die, git, now, out
from dan.landing.shared.findings import raise_security_findings, security_findings
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts


def cmd_land_hold(team, a, *, ports: LandingPorts):
    """Hold a queue entry out of queue-run with who held it, when and why (queue prints it), or release it. A
    land-hold needs a reason and records who held it and when. A hold written without a reason (a bare true) shows
    in queue as `held, no reason recorded`. Under [land] v55, a.wo that names no queue entry is taken as a change. A
    hold (hold_squash) needs it to be a zone's squash out, else exit 5, and holds that squash out of every batch and out of a land-change that names it; a
    release (release_squash) lifts the hold recorded under it. An unknown name (unknown_revision) is `not queued`,
    exit 5, unless a release finds a hold recorded under that name; any other library fault exits 1. The reason is
    asked for before the library runs."""
    p = entry_path(team, a.wo, ports=ports)
    if p is None:
        team.v55 or die(ports, f"{a.wo} is not queued")
        if a.release:
            return ports.release_squash(team, a.wo)
        return ports.hold_squash(team, a.wo, _land_hold_because(a, ports=ports))
    e = json.loads(ports.files.read_text(p))
    if a.release:
        e.pop("hold", None) or die(ports, f"{a.wo} is not held", 2)
        message = "released"
    else:
        because = _land_hold_because(a, ports=ports)
        e["hold"] = {"by": ports.actor, "at": now(ports), "because": because}
        message = f"held ({because})"
    ports.files.write_text(p, json.dumps(e, indent=1) + "\n")
    print(f"{a.wo}: {message}")



def _land_hold_because(a, *, ports: LandingPorts):
    return (a.because or "").strip() or die(ports,
        f"say why, or release: land-hold {a.wo} --because '<reason>' | land-hold {a.wo} --release", 2)


def cmd_land_cancel(team, a, *, ports: LandingPorts):
    """Take a waiting entry out of the queue under the lock, not from under a running landing.
    Its work orders stay unlanded; each member's zone is told, and landed.log gets a "cancelled" row with the
    reason and the cancelling session."""
    with Lock(ports, team):
        p = entry_path(team, a.wo, ports=ports) or die(ports, f"{a.wo} is not queued")
        e = json.loads(ports.files.read_text(p))
        ports.files.remove(p)
        team.log({"time": now(ports), "wos": e["wos"], "result": "cancelled", "reason": a.reason or "no reason given",
                  "by": ports.actor})
    for w in e["wos"]:
        rec = team.wo(w)
        rec.pop("queued", None)
        team.save_wo(rec)
        team.notify(f"Coord-{rec['zone']}", "NOTE", f"{w} was taken out of the landing queue"
                    + (f": {a.reason}" if a.reason else "") + ". Its tree is as it was; queue it again with land.")
    print(f"cancelled: {', '.join(e['wos'])}")


def cmd_land_next(team, a, *, ports: LandingPorts):
    if not ports.files.exists(team.wo_file(a.wo)):
        die(ports, f"{a.wo} has landed or has no record: nothing to move")
    p = entry_path(team, a.wo, ports=ports) or die(ports, f"{a.wo} is not queued")
    e = json.loads(ports.files.read_text(p))
    if e.get("hold"):
        # A hold set because members' branches moved is re-set by the next pass: its way out is cancel and land again.
        die(ports, ports.moved_line(team, a.wo, e, "is held")
            or f"{a.wo} is held: release it with wo-hold {a.wo} --release first")
    # Queue order is filename order and stamps start with the year; "0-<decreasing>" sorts first, latest first.
    # queue-run's priority order (queue_priorities, D575) gives a "0-" entry -1, so it stays ahead of every class.
    ports.files.move_atomic(p, p.with_name(f"0-{10**13 - int(ports.clock.now() * 1000):013d}-{a.wo}.json"))
    print(f"{a.wo}: moved to the front")


def cmd_wo_retire(team, a, *, ports: LandingPorts):
    """Close one git work order (problem 7): its tree removed, its branch kept as refs/archive/wo/<wo>, its record kept as
    <wo>.retired.json. Refused for a v5.5 request folder (folder-remove closes it) and while queued, and for a tree with
    uncommitted changes unless --force. The security findings in the tree's guard file are read before anything is
    removed (security_findings), and a guard file that cannot be read dies with the tree kept; once the record is
    retired, each is raised to the orchestrator (raise_security_findings): the tree was removed without a join, so
    no publish files them; they are raised only."""
    identity = resolve_request(ports, team, a.wo)
    wo, tree = identity.wo, identity.tree
    live = ports.files.exists(team.wo_file(wo))
    if live:
        rec = team.wo(wo)
    else:
        if not identity.zone or not ports.files.is_dir(tree):
            die(ports, f"unknown work order {wo}")
        rec = {"wo": wo, "zone": identity.zone, "tree": str(tree),
               "branch": f"wo/{identity.zone}/{wo}", "unregistered": True}
    refuse_request_folder(ports, rec, "remove it with folder-remove")
    if entry_path(team, wo, ports=ports):
        die(ports, f"{wo} is queued: land-cancel it first")
    branch = rec.get("branch") or f"wo/{identity.zone}/{wo}"
    registered = identity.registration
    if registered and registered.branch != f"refs/heads/{branch}":
        die(ports, str(WrongBranch(tree, registered.branch, f"refs/heads/{branch}")))
    if not registered and ports.files.exists(tree / ".git"):
        die(ports, f"{tree}: not registered on refs/heads/{branch}")
    if not live:
        team.save_wo(rec)
    _retire_tree(ports, team, a, rec, wo, tree, branch)


def _retire_tree(ports: LandingPorts, team, a, rec: dict, wo: str, tree: Path, branch: str) -> None:
    try:
        findings = security_findings(ports, tree) if ports.files.is_dir(tree) else []
    except Exception as e:
        die(ports, f"{wo}: its review findings cannot be read: {e}; {tree} kept, nothing recorded")
    if ports.files.is_dir(tree) and not ports.files.exists(tree / ".git"):
        if not a.force:
            die(ports, f"{wo}: {tree} is not a git worktree; --force removes the folder")
        ports.files.remove_tree(tree)
    if ports.files.is_dir(tree):
        dirty = out(ports, tree, "status", "--porcelain", "--untracked-files=normal")
        if dirty and not a.force:
            die(ports, f"{wo}: uncommitted changes in {tree}; commit them, or --force to drop them:\n{dirty[:800]}")
        merging = Path(out(ports, tree, "rev-parse", "--path-format=absolute", "--git-dir"))
        for f in ("MERGE_HEAD", "REVERT_HEAD", "CHERRY_PICK_HEAD"):
            if ports.files.exists(merging / f):
                git(ports, tree, {"MERGE_HEAD": "merge", "REVERT_HEAD": "revert", "CHERRY_PICK_HEAD": "cherry-pick"}[f],
                    "--abort", check=False)
    tip = git(ports, team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{branch}", check=False).stdout.strip()
    if tip:
        git(ports, team.repo, "update-ref", f"refs/archive/wo/{wo}", tip)
    if ports.files.is_dir(tree):
        r = git(ports, team.repo, "worktree", "remove", *(["--force", "--force"] if a.force else []), str(tree), check=False)
        if r.returncode:
            die(ports, f"{wo}: git would not remove {tree}: {r.stderr.strip()[:400]}")
    git(ports, team.repo, "worktree", "prune", check=False)
    if tip:
        git(ports, team.repo, "branch", "-D", branch, check=False)
    rec["retired"] = now(ports)
    if a.reason:
        rec["retired_reason"] = a.reason
    save_record(ports, team.wo_file(wo).with_suffix(".retired.json"), rec)
    ports.files.remove(team.wo_file(wo))
    raise_security_findings(team, rec, findings)
    print(f"retired {wo}" + (f" (branch kept as refs/archive/wo/{wo})" if tip else ""))

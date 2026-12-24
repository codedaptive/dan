"""Resolve ended work that should not be joined."""
from collections.abc import Callable

import dan.landing.folders.coordinators as folders_coordinators
from dan.landing.findings.counts import aware_time
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.retirement import retire_request
from dan.landing.shared.commands import CommandResult
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam

from .records import tree_record


def ended_disqualified(team: LandingTeam, rec: dict, own: str, git: Callable[..., CommandResult],
                       *, ports: LandingPorts) -> bool:
    """Keep foreign or replaced work and retire fully carried work before joining."""
    expected = f"refs/heads/req/{rec['zone']}/{rec['workspace']}"
    found = ports.git_history.symbolic_ref(str(rec["tree"]))
    if found != expected:
        _keep(team, rec, f"found {found or 'detached HEAD'}; need {expected}", ports)
        return True
    if carried := _carried(git, rec, expected, set(own.splitlines())):
        rec["carried"] = carried
        rec["drop_reason"] = "every own commit is carried; preserve the original tip"
        remove_request_tree(ports, team, rec, drop=True)
        retire_request(ports, team, rec, "carried")
        return True
    if reason := _replacement(team, rec, ports):
        _keep(team, rec, reason, ports)
        return True
    return False


def _keep(team, rec, reason, ports):
    text = f"kept {rec['wo']}: {reason}"
    print(text)
    head = ports.git_history.resolve(str(rec["tree"]))
    if rec.get("ended_kept", {}).get("head") == head:
        return
    team.notify(folders_coordinators.zone_coordinator(team, rec["zone"]), "NOTE", text)
    rec["ended_kept"] = {"head": head, "reason": reason}
    team.save_wo(rec)


def _carried(git, rec, expected, remaining):
    """Find the first ancestor or patch match for each own commit, or none if incomplete."""
    zone = f"refs/heads/zone/{rec['zone']}"
    refs = git("for-each-ref", "--format=%(refname)", "refs/heads/req/", "refs/wuji/dropped/").stdout.splitlines()
    carried = {}
    for ref in [zone, *refs]:
        if ref == expected:
            continue
        if ref != zone:
            missing = git("rev-list", "HEAD", "--not", ref, rec["bookmark"], *rec.get("merge_parents", [])).stdout
            carried.update(dict.fromkeys(remaining.difference(missing.splitlines()), ref))
            remaining.difference_update(carried)
        if remaining:
            rows = git("cherry", ref, "HEAD").stdout.splitlines()
            patches = {row[2:] for row in rows if row.startswith("- ")}
            carried.update(dict.fromkeys(remaining & patches, ref))
            remaining.difference_update(patches)
        if not remaining:
            return carried
    return None


def _replacement(team, rec, ports):
    cut = aware_time(rec.get("cut"))
    if cut is None:
        return None
    live = team.wo_file(rec["wo"])
    for path in ports.files.glob(team.dir / "wo", "*.json"):
        if path == live:
            continue
        other = tree_record(path, ports=ports)
        if not other or other.get("zone") != rec["zone"] or other.get("workspace") != rec["workspace"]:
            continue
        later = aware_time(other.get("cut"))
        if later is not None and later > cut:
            return f"replaced by {path.name}"
    return None

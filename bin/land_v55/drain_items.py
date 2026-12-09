from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def drain_items(team: Team, cfg: Path) -> list[dict]:
    """What still holds the team from its quiet point (SPEC v5.5 §11 step 2), as {"kind", "name", "zone"} dicts in
    kind order: each request folder not joined, each squash out, each landing in flight, each landing set open, and
    each zone whose branch is not at the base's commit and is either not descended from it or ahead of it by more than
    receipt-only changes, or whose diff from the base cannot be read. Reads only; cfg is the jj config zone_squash
    runs with."""
    return [*_requests(team), *_squashes(team, cfg), *_landings(team), *_sets(team), *_zones(team)]


def _item(kind: str, name: str, zone: str | None) -> dict:
    return {"kind": kind, "name": name, "zone": zone}


def _requests(team):
    # open_records already leaves out .landed and .retired records; a "joined" key marks a folder joined (§11 step 2).
    return [_item("request", rec.get("wo") or path.stem, rec.get("zone"))
            for path, rec in host.open_records(team) if "joined" not in rec]


def _squashes(team, cfg):
    found = [(zone, host.zone_squash(team, zone, cfg)) for zone in host.v55_zones(team)]
    return [_item("squash", change, zone) for zone, change in found if change]


def _landings(team):
    path = team.dir / host.LANDING_FILE
    if not path.is_file():
        return []
    return [_item("landing", member["change_id"], member.get("zone"))
            for member in host.landing_members(host.json.loads(path.read_text()))]


def _sets(team):
    # Read directly, not through zone_set, which refuses under history "ccwuji".
    path = team.dir / host.SETS_FILE
    return [_item("set", name, None) for name in host.json.loads(path.read_text())] if path.is_file() else []


def _commit(team, branch):
    # The branch's commit, or "" when git has no such branch. A colocated jj repo exports its bookmarks to
    # refs/heads, and ccwuji keeps zone/<zone> branches, so one git read serves both histories.
    read = host.git(team.repo, "rev-parse", "--verify", "-q", f"refs/heads/{branch}^{{commit}}", check=False)
    return read.stdout.strip() if read.returncode == 0 else ""


def _receipts_only(team, base, commit):
    # True when commit descends from base and the net diff base..commit changes only receipt files (validation/jin/
    # and .jin/, at the root or nested): such a zone holds nothing to publish. A diff git could not read is not quiet.
    if host.git(team.repo, "merge-base", "--is-ancestor", base, commit, check=False).returncode != 0:
        return False
    # --no-renames: a rename lists its source too, so code moved into a receipt folder still counts as code.
    diff = host.git(team.repo, "diff", "--name-only", "--no-renames", base, commit, check=False)
    if diff.returncode != 0:
        return False
    return all(n.startswith(("validation/jin/", ".jin/")) or "/validation/jin/" in n or "/.jin/" in n
               for n in diff.stdout.split())


def _zones(team):
    # A zone is at the base when its commit is the base's commit, or descends from it with only receipt files
    # changed; a zone with no branch holds nothing.
    base = _commit(team, team.m.get("base", "main"))
    commits = [(zone, _commit(team, f"zone/{zone}")) for zone in host.v55_zones(team)]
    return [_item("zone", zone, zone) for zone, commit in commits
            if commit and commit != base and not (base and _receipts_only(team, base, commit))]

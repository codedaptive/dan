from __future__ import annotations

from fnmatch import fnmatchcase
from pathlib import Path

import dan.landing.checks.inventory as checks_inventory
from dan.landing.landing.workspace import team_env
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def in_cover(covers: list[str], paths: list[str], *, folders: bool = False) -> bool:
    """Whether a check's covers take in one of paths by ccjin's covers rule (SPEC v5.5 §8 step 3, "On a team that
    tests through ccjin", rule 3): covers [] is the whole repository, so True; otherwise a cover takes in a path when
    its "/"-separated parts match the path's leading parts one by one, each with a case-sensitive fnmatch, and the
    cover has no more parts than the path (`src` covers src/deep/d.py, `*.py` covers top.py but not src/a.py). One
    trailing "/" of a cover is stripped. When selecting for sparse folders, a cover inside a
    requested folder also intersects it. Matching the common prefix avoids enumerating every descendant."""
    return not covers or any(_covers(cover, path, folders) for cover in covers for path in paths)


def _covers(cover: str, path: str, folders: bool) -> bool:
    parts, path_parts = cover.removesuffix("/").split("/"), path.split("/")
    return (folders or len(parts) <= len(path_parts)) and all(map(fnmatchcase, path_parts, parts))


def cover_members(ports: LandingPorts, team: Team, folder: Path, rec: dict, checks: list[str | None]) -> list[str]:
    """The change IDs, in batch order (landing_members), of the landing's members that lie in the cover of at least
    one of checks (SPEC v5.5 §8 step 3, "On a team that tests through ccjin", rule 3): the set ccjin hashes for the
    check's receipts. A member's files are its own commit's diff, `git diff --name-only --no-renames <commit>^ <commit>`
    in team.repo, not the record's "changed" (which also lists CodeGraph dependents); without renames a file the
    member moves counts by its old path and its new one, so a move out of a covered folder is in cover by its old
    path. A check takes the member in when
    `<ccjin> status --level integration <its files that are files in folder> --json`, run in folder with the
    integration environment, lists the check (ccjin's own selection: covers, also, the run file, pin files), when
    `<ccjin> checks --json` gives the check covers [] (the whole repository), or when one of its files that is not a
    file in folder (deleted) is in the check's covers (in_cover).
    A member that cannot be ruled out is in cover: a check None, ccjin not found, an answer that does not start or
    is not a JSON object with a checks list or has an "error" key, a check the checks answer lacks, or a diff that
    cannot be read."""
    members = ports.landing_members(rec)
    ccjin = ports.find_tool("ccjin")[0]
    if None in checks or not ccjin:
        return [member["change_id"] for member in members]
    env = team_env(ports, team, "integration")
    listed = checks_inventory.ccjin_answer(ports, ccjin, ["checks", "--json"], folder, env)
    known = None if listed is None else {check.get("id"): check for check in listed}
    return [
        member["change_id"]
        for member in members
        if _takes_in(ports, team, folder, ccjin, env, known, checks, member["commit"])
    ]


def _takes_in(
    ports: LandingPorts,
    team: Team,
    folder: Path,
    ccjin: str,
    env: dict,
    known: dict | None,
    checks: list[str],
    commit: str,
) -> bool:
    files = _files(ports, team, commit)
    if files is None or known is None or any(check not in known for check in checks):
        return True
    deleted = [path for path in files if not is_file(folder / path, ports=ports)]
    if any(in_cover(known[check].get("covers") or [], deleted) for check in checks):
        return True
    present = [path for path in files if path not in deleted]
    if not present:
        return False
    status = checks_inventory.ccjin_answer(
        ports, ccjin, ["status", "--level", "integration", *present, "--json"], folder, env
    )
    return status is None or any(check.get("id") in checks for check in status)


def _files(ports: LandingPorts, team: Team, commit: str) -> list[str] | None:
    """The files the commit's own diff touches, or None when the diff cannot be read."""
    try:
        diff = git(ports, team.repo, "diff", "--name-only", "--no-renames", f"{commit}^", commit, check=False)
    except OSError:
        return None
    return [path for path in diff.stdout.splitlines() if path] if diff.returncode == 0 else None

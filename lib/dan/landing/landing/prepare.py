from __future__ import annotations

from pathlib import Path

import dan.landing.publication.reset as publication_reset
from dan.landing.land_files import (
    LANDING_FILE,
    POSITIONS_FILE,
)
from dan.landing.positions.guard import record_positions, recorded_positions
from dan.landing.shared.commands import die, git
from dan.landing.shared.literal_git import literal_git
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def clean_integration_folder(ports: LandingPorts, team: Team, folder: Path) -> None:
    """The integration folder clean before a landing moves integration (SPEC v5.5 §8 step 1): its git status, untracked
    files included and ignored ones not, is read. A changed or untracked build lockfile (a basename in
    lane_walls.LOCKFILES) is the output of a build run there: a tracked one goes back to the folder's HEAD, in the index
    and the work tree, and an untracked one is removed. Any other changed or untracked path is someone's work: refused,
    exit 5, naming every such path, with nothing restored, removed or moved."""
    from dan.paths import walls as lane_walls

    tracked, untracked, other = [], [], []
    for status, path in _status(ports, folder):
        if Path(path).name not in lane_walls.LOCKFILES:
            other.append(path)
        elif status == "??":
            untracked.append(path)
        else:
            tracked.append(path)
    if other:
        die(
            ports,
            f"land-change: the integration folder {folder} holds changes that are not build output: "
            f"{', '.join(other)}; nothing moved",
        )
    if tracked:
        try:
            literal_git(ports, folder, "restore", "--source=HEAD", "--staged", "--worktree", "--", *tracked)
        except GitError as error:
            die(ports, f"land-change: could not restore {', '.join(tracked)} in {folder}: {error}; nothing moved", 1)
    for path in untracked:
        ports.files.remove(folder / path)


def _status(ports: LandingPorts, folder: Path) -> list[tuple[str, str]]:
    """(XY status, path) for each changed or untracked path in folder, from `git status --porcelain -z`. A rename or
    copy names its source after its path; the source is listed too, as changed."""
    fields = git(ports, folder, "status", "--porcelain", "-z", "--untracked-files=all").stdout.split("\0")
    rows, i = [], 0
    while i < len(fields) and fields[i]:
        status, path = fields[i][:2], fields[i][3:]
        rows.append((status, path))
        if status[0] in "RC":
            i += 1
            rows.append((status, fields[i]))
        i += 1
    return rows


def integration_onto_base(ports: LandingPorts, team: Team, folder: Path) -> None:
    """Before a landing, put integration on base when its recorded position is behind base's (SPEC v5.5 §8 step 4,
    G8: a refused publish leaves integration on the origin it saw, and origin can move again before the positions are
    accepted). With no landing in flight (no LANDING_FILE), the integration folder, which must be on the integration
    branch (else exit 1, nothing moved), is fast-forwarded onto base's recorded commit (git merge --ff-only); with a
    landing in flight, integration is reset onto the visible commit of base's change (reset_onto). Either way its
    position is recorded (S-1) and printed. Integration off base's line is landed onto as it is; a missing or equal
    position needs nothing."""
    refs = recorded_positions(ports, team.dir / POSITIONS_FILE) or {}
    base = team.m.get("base", "main")
    integ_ref = f"refs/heads/{team.integration}"
    base_sha, integ = refs.get(f"refs/heads/{base}"), refs.get(integ_ref)
    if base_sha is None or integ is None or base_sha == integ:
        return
    if git(ports, team.repo, "merge-base", "--is-ancestor", integ, base_sha, check=False).returncode != 0:
        return
    if ports.files.exists(team.dir / LANDING_FILE):
        position = publication_reset.reset_onto(ports, team, folder, base_sha)
    else:
        position = _fast_forward(ports, folder, integ_ref, base_sha)
    record_positions(ports, team, {integ_ref: position}, "land-change")
    ports.emit(f"{team.integration} moved from {integ} onto {base} at {position} before landing (G6 lands on origin)")


def _fast_forward(ports: LandingPorts, folder: Path, integ_ref: str, base_sha: str) -> str:
    head = git(ports, folder, "symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
    if head != integ_ref:
        die(ports, f"land-change: {folder} is on {head or 'a detached HEAD'}, not {integ_ref}; integration not moved", 1)
    git(ports, folder, "merge", "--ff-only", "-q", base_sha)
    return git(ports, folder, "rev-parse", "HEAD").stdout.strip()

from __future__ import annotations

from pathlib import Path

import dan.landing.folders.coordinators as folders_coordinators
import dan.landing.moves.worktree as moves_worktree
from dan.landing.documents.squash import request_squash_ref
from dan.landing.folders.index import seed_folder
from dan.landing.folders.setup import ensure_ccwuji_repo
from dan.landing.land_files import (
    INTEGRATION_FOLDER,
)
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def integration_folder(ports: LandingPorts, team: Team) -> Path:
    """The team's integration folder, made on first use: a git worktree on the integration branch. Every call first
    runs ensure_ccwuji_repo (a no-op once its marker is written). Each call also starts an index seed (seed_folder, when
    one is due), without waiting for it."""
    folder = team.root / INTEGRATION_FOLDER
    ensure_ccwuji_repo(ports, team)
    if not ports.files.exists(folder):
        ports.files.ensure_folder(folder.parent)  # add_zone_folder makes the folder, never its parent
        ports.history.add_zone_folder(team.repo, folder, INTEGRATION_FOLDER, team.integration, ["."])
        # Q-58, S-11: marks, best effort, the build output that exists now;
        # the hourly sweep marks what builds make later.
        ports.exclude_build_dirs(folder)
    # All three callers hold the landing lock: land_under_zit_lock (under cmd_land_change's), cmd_land_verdict and
    # cmd_back_out, so the seed is started and never waited for here.
    seed_folder(ports, team, folder, wait=False)
    return folder


def zone_squash(ports: LandingPorts, team: Team, zone: str) -> str | None:
    """The change ID of the zone's squash out onto base (settled S-2), or None; asked in team.repo, so no zone folder's
    working copy is snapshotted while a ZIT or a join runs there. For a `docs:<request>` key, the change ID of its
    request squash (request_squash_ref), or None once its ref is gone."""
    if zone.startswith("docs:"):
        ref = request_squash_ref(ports, team, zone)
        return None if ref is None else ref[2]
    return ports.history.squash_out(team.repo, team.repo, team.m.get("base", "main"), f"zone/{zone}")


def zone_squash_commit(ports: LandingPorts, team: Team, zone: str) -> str | None:
    """The current commit ID of the zone's squash out (zone_squash's change, resolved), or None when the zone has none
    or its change does not resolve, so one such zone never stops the others. For a `docs:<request>` key, the commit of
    its request squash ref (request_squash_ref), or None once the ref is gone."""
    if zone.startswith("docs:"):
        ref = request_squash_ref(ports, team, zone)
        return None if ref is None else ref[1]
    return moves_worktree.squash_commit(ports, team, zone_squash(ports, team, zone))


def zone_at_commit(ports: LandingPorts, team: Team, commit: str, what: str | None) -> str | None:
    """The first of v55_zones whose squash out is at commit (zone_squash_commit); else die (exit 5) with
    `<what>: no zone's squash out is at <commit>`, or, with what None, None."""
    zone = next((z for z in folders_coordinators.v55_zones(team) if zone_squash_commit(ports, team, z) == commit), None)
    if zone is None and what is not None:
        die(ports, f"{what}: no zone's squash out is at {commit}")
    return zone

from __future__ import annotations

import base64
import json
from pathlib import Path

import dan.landing.landing.membership as landing_membership
from dan.landing.folders.receipts import replay_receipts
from dan.landing.land_files import (
    LANDING_FILE,
)
from dan.landing.positions.guard import record_positions
from dan.landing.shared.commands import now, out
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def recommit_g7_receipts(ports: LandingPorts, team: Team, rec: dict, landed: dict, folder: Path) -> None:
    """Commit again the receipts rec's G7 receipts commit held under validation/jin/, read from git (a path the
    commit deleted, which git show cannot read, as None), as commit_g7_receipts records them; save landed."""
    if receipts := rec.get("g7_receipts"):
        commit = receipts["commit"]
        paths = out(ports, team.repo, "diff", "--name-only", f"{commit}^", commit, "--", "validation/jin/").splitlines()
        shown = {path: ports.proc.run(["git", "show", f"{commit}:{path}"], cwd=team.repo) for path in paths}
        new = commit_receipts(
            ports, folder, "G7", {path: s.stdout if s.returncode == 0 else None for path, s in shown.items()}
        )
        if new:
            record_positions(ports, team, {f"refs/heads/{team.integration}": new}, "receipts: G7")
            landed["g7_receipts"] = {"commit": new, "held": receipts["held"]}
    save_record(ports, team.dir / LANDING_FILE, landed)


def commit_receipts(ports: LandingPorts, folder: Path, gate: str, file_set: dict) -> str | None:
    """Commit a receipts file set as one receipts-only commit (SPEC-tatertot-stage5 §2 G4 steps 2-4, G7) and return
    its commit ID; G4 commits on zone/<zone>, G7 on integration. The set is replayed in the folder as it stands
    (replay_receipts) and its paths are committed as `receipts: <gate>` through commit_files (`ccwuji commit-files`,
    SPEC-cli 06): ccwuji commits on the folder's own zone, or on integration inside a landing. The caller holds the lock its gate runs under (G4 the zone's ZIT lock, G7 the landing lock). An empty set
    makes no commit and no ccwuji call, and returns None."""
    if not file_set:
        return None
    replay_receipts(ports, folder, file_set)
    return ports.history.commit_files(folder, list(file_set), f"receipts: {gate}")


def commit_g7_receipts(ports: LandingPorts, team: Team, rec: dict, folder: Path) -> None:
    """G7's receipts commit on integration before G8 (SPEC-tatertot-stage5 §2 G7), at land-verdict pass on a ccjin
    team, and at a fail whose record names failures, so a publish the base run allows carries them, under the landing
    lock. First the integration folder's receipts are captured (_changed): each path under validation/jin/ that the
    folder changed, with its content on disk, or None when it is gone; and the paths outside validation/jin/ that it
    changed, which stay out of the commit. Then G7's set is laid over the held G9 set (held_receipts; G7 wins on a
    path in both) and its paths are committed on integration as `receipts: G7` through commit_files
    (commit_receipts). A commit moves integration, so its new position is recorded (record_positions) for the next
    land-change's position guard, and the commit and the held paths it took go on rec under "g7_receipts", saved in
    LANDING_FILE: the publish drops the held set only when that record names held paths and only once base has moved
    (drop_taken_receipts), so a refused publish keeps it. Nothing to commit: no commit_files call and rec's
    "g7_receipts" left as it is. Each left-out path is printed, and a landed.log row names the landing's changes, the
    receipts commit (None without one) and the left-out paths."""
    receipts, left_out = _changed(ports, folder)
    g7 = {
        path: ports.files.read_bytes(folder / path) if is_file(folder / path, ports=ports) else None
        for path in receipts
    }
    held = held_receipts(ports, team)
    commit = commit_receipts(ports, folder, "G7", {**held, **g7})
    if commit:
        record_positions(ports, team, {f"refs/heads/{team.integration}": commit}, "receipts: G7")
        rec["g7_receipts"] = {"commit": commit, "held": sorted(held)}
        save_record(ports, team.dir / LANDING_FILE, rec)
        ports.emit(f"land-verdict: receipts: G7 {commit}")
    for path in left_out:
        ports.emit(f"land-verdict: left out of the receipts commit: {path}")
    team.log(
        {
            "time": now(ports),
            "g7": [member["change_id"] for member in landing_membership.landing_members(rec)],
            "receipts": commit,
            "left_out": left_out,
        }
    )


def _changed(ports: LandingPorts, folder: Path) -> tuple[list[str], list[str]]:
    """The paths the folder changed, from its root: those under validation/jin/, then those outside it, as git's
    status lists them, untracked files included and a rename by its new path."""
    status = ports.history_git(["status", "--porcelain", "-uall"], folder).stdout.splitlines()
    paths = [line[3:].split(" -> ")[-1] for line in status]
    return (
        [path for path in paths if path.startswith("validation/jin/")],
        [path for path in paths if not path.startswith("validation/jin/")],
    )


def held_receipts_file(team: Team) -> Path:
    """The file under team.dir that holds G9's receipts file set until the next G7 receipts commit takes it
    (SPEC-tatertot-stage5 §2 G9, "Where it waits": outside the integration folder): hold_receipts writes it,
    held_receipts reads it, and a publish drops it once base has moved onto the G7 receipts commit that took it
    (drop_taken_receipts); a refused publish, or one with no such commit, keeps it."""
    return team.dir / "v55-held-receipts.json"


def held_receipts(ports: LandingPorts, team: Team) -> dict[str, bytes | None]:
    """The receipts file set G9 holds for the next G7 receipts commit (held_receipts_file): {path: content, or None
    for a removed file}; {} when none is held. The file keeps each content base64-encoded, so any bytes survive JSON."""
    path = held_receipts_file(team)
    if not is_file(path, ports=ports):
        return {}
    return {
        name: None if content is None else base64.b64decode(content)
        for name, content in json.loads(ports.files.read_text(path)).items()
    }


def hold_receipts(ports: LandingPorts, team: Team, file_set: dict[str, bytes | None]) -> None:
    """Hold a G9 receipts file set outside the integration folder until the next G7 receipts commit takes it
    (SPEC-tatertot-stage5 §2 G9, "Where it waits"): merged into what is held already (held_receipts), the later set
    winning on a path in both, and written whole (save_record) to held_receipts_file, each content base64-encoded and
    a removal kept as null. The caller holds the landing lock, under which G7 reads the held set and the publish drops
    it once G7's receipts commit took it (drop_taken_receipts)."""
    held = {**held_receipts(ports, team), **file_set}
    save_record(
        ports,
        held_receipts_file(team),
        {
            path: None if content is None else base64.b64encode(content).decode("ascii")
            for path, content in held.items()
        },
    )


def drop_taken_receipts(ports: LandingPorts, team: Team, rec: dict) -> None:
    """Drop the held G9 set (held_receipts_file) once base has moved, only when rec's G7 receipts commit took it
    (rec["g7_receipts"]["held"], which commit_g7_receipts writes): a publish with no such commit (a comment-only
    squash published at land-change, a G7 with no steps, or nothing held when G7 committed) leaves the set held for
    the next G7 receipts commit (SPEC-tatertot-stage5 §2 G9, "Where it waits"). Callers hold the landing lock that
    land-verdict pass holds over that commit and the publish."""
    if rec.get("g7_receipts", {}).get("held"):
        ports.files.remove(held_receipts_file(team), missing_ok=True)

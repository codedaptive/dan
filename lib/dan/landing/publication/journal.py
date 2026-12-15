from __future__ import annotations

import datetime as dt
import json

from dan.landing.land_files import (
    LANDING_FILE,
)
from dan.landing.review.publications import published_rows
from dan.landing.shared.commands import git, out
from dan.landing.shared.records import save_record
from dan.paths.landing import PUBLISHED_FILE
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def pack_refs(ports: LandingPorts, team: Team) -> None:
    try:
        result = git(ports, team.repo, "pack-refs", "--all", check=False)
        if not result.returncode:
            return
        error = result.stderr or f"git exited {result.returncode}"
    except OSError as exc:
        error = str(exc)
    ports.emit(f"pack-refs: {team.repo}:", error.partition("\n")[0], file=ports.stderr())


def set_published(ports: LandingPorts, team: Team, landing_set: dict) -> bool:
    """Whether every member of the landing set has published its own squash since the set was named (SPEC v5.5 §17
    step 8). A member counts once a PUBLISHED_FILE row of its zone, timed at or after "named", names the member's work
    order in its "wos" (the squash its request joined into) or carries a change ID other than the one the set's
    "squashed" holds for the zone (a squash made after naming), so an older squash still landing when the set was
    named does not end it. A set record without "squashed" counts any such row of the member's zone."""
    named = dt.datetime.fromisoformat(landing_set["named"])
    squashed = landing_set.get("squashed", {})
    rows = [row for row in published_rows(ports, team) if dt.datetime.fromisoformat(row["time"]) >= named]
    return all(
        any(
            row["zone"] == member["zone"]
            and (member["wo"] in row.get("wos", ()) or row["change_id"] != squashed.get(member["zone"]))
            for row in rows
        )
        for member in landing_set["members"]
    )


def record_g7_tested(ports: LandingPorts, team: Team, rec: dict) -> None:
    rec["g7_tested"] = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    save_record(ports, team.dir / LANDING_FILE, rec)


def append_published_row(ports: LandingPorts, team: Team, row: dict) -> None:
    """A resumed publication appends each change at a commit only once."""
    path = team.dir / PUBLISHED_FILE
    if ports.files.exists(path):
        for line in ports.files.binary_lines(path):
            try:
                old = json.loads(line)
            except ValueError:
                continue
            if (
                isinstance(old, dict)
                and old.get("change_id") == row["change_id"]
                and old.get("commit") == row["commit"]
            ):
                return
    ports.files.append(path, json.dumps(row) + "\n")


def save_unfinished_members(ports: LandingPorts, team: Team, rec: dict, remaining: list[dict], shared: dict) -> None:
    """Save unfinished members for retry without masking the original publication error."""
    if not remaining:
        return
    if len(remaining) == 1:
        retry = {**remaining[0], **shared, "review_commit": remaining[0]["commit"]}
    else:
        retry = {**rec, **shared, "batch": remaining}
        retry.pop("g7_placeless", None)
    landing = team.dir / LANDING_FILE
    try:
        save_record(ports, landing, retry)
    except Exception as error:
        ports.emit(
            f"Failed to save {', '.join(member['change_id'] for member in remaining)} back to {landing}: "
            f"{' '.join(str(error).splitlines())}",
            file=ports.stderr(),
        )

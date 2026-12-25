"""accepted_publications: the PUBLISHED_FILE rows for landings base reached outside this tool, written by
accept-positions."""

from __future__ import annotations

from pathlib import Path

from dan.paths.landing import PUBLISHED_FILE
from dan.landing.records.lines import append_row
from dan.landing.review.publications import published_rows
from dan.landing.shared.commands import git
from dan.landing.shared.land_subject import land_subject
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

_CHANGE, _ZONE = "Wuji-Change-Id", "Wuji-Zone"


def accepted_publications(
    ports: LandingPorts, team: Team, recorded: dict[str, str] | None, current: dict[str, str]
) -> None:
    """When base's ref is now at a commit other than its recorded position, give each landed squash on base's
    first-parent line from the recorded base (exclusive) to the new base, oldest first, the row publish_landing
    gives it (published_row, appended to PUBLISHED_FILE), print `published <change_id> to <base> at <target>
    (accept-positions)` and close the findings it fixes (close_published_fixes). A recorded base that is missing or
    not an ancestor of the new base reads only the new base commit. A change already in PUBLISHED_FILE gets no
    second row. Callers hold the landing lock."""
    base = team.m.get("base", "main")
    target = current.get(f"refs/heads/{base}", "")
    old = (recorded or {}).get(f"refs/heads/{base}", "")
    if not target or target == old:
        return
    published = {row.get("change_id") for row in published_rows(ports, team)}
    for commit in _first_parent_line(ports, team.repo, old, target):
        rec = _landing(ports, team.repo, commit)
        if rec is None or rec["change_id"] in published:
            continue
        published.add(rec["change_id"])
        append_row(ports.files, team.dir / PUBLISHED_FILE, ports.published_row(rec, target, team.repo))
        ports.output(f"published {rec['change_id']} to {base} at {target} (accept-positions)")
        ports.close_published_fixes(team, rec["change_id"], target, rec["commit"])


def _first_parent_line(ports: LandingPorts, repo: Path, old: str, target: str) -> list[str]:
    """The commits on target's first-parent line after old, oldest first; [target] when old is missing or is not
    an ancestor of target."""
    if old and git(ports, repo, "merge-base", "--is-ancestor", old, target, check=False).returncode == 0:
        return git(ports, repo, "rev-list", "--first-parent", "--reverse", f"{old}..{target}").stdout.split()
    return [target]


def _landing(ports: LandingPorts, repo: Path, commit: str) -> dict | None:
    """The landed squash at commit as {change_id, zone, commit (the squash), position (commit)}: commit itself when
    it carries the trailers, else its second parent when commit is a land merge of that squash (land_subject);
    None when commit is neither."""
    parents, message = ports.commit_header(repo, commit)
    own = _trailers(message)
    if own:
        return {**own, "commit": commit, "position": commit}
    if len(parents) < 2:
        return None
    squash = _trailers(ports.commit_header(repo, parents[1])[1])
    landed = land_subject(message[0].strip()) if message else None
    if squash and landed and landed[0] == squash["change_id"]:
        return {**squash, "commit": parents[1], "position": commit}
    return None


def _trailers(message: list[str]) -> dict | None:
    """{change_id, zone} from the message's Wuji-Change-Id and Wuji-Zone lines; None unless it has both."""
    found = dict(
        line.strip().split(": ", 1) for line in message if line.strip().startswith((f"{_CHANGE}: ", f"{_ZONE}: "))
    )
    if _CHANGE not in found or _ZONE not in found:
        return None
    return {"change_id": found[_CHANGE], "zone": found[_ZONE]}

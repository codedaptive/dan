"""accept-positions writes PUBLISHED_FILE rows for landings base reached outside this tool."""

from __future__ import annotations

from pathlib import Path

from dan.landing.documents.queue import queue_docs_job
from dan.landing.findings.squash import file_squash_fix_forwards
from dan.landing.folders.names_request import names_request
from dan.landing.folders.end_landed_sets import end_landed_sets
from dan.landing.positions.clear_request_squashes import clear_request_squashes
from dan.landing.positions.first_parent_paths import first_parent_paths
from dan.landing.positions.hotfix_commit import hotfix_commit
from dan.landing.positions.landed_squash import landed_squash
from dan.landing.positions.stale_checkout import refuse_stale_checkout_after_move
from dan.landing.records.lines import append_row
from dan.landing.review.publications import published_rows
from dan.landing.shared.commands import git
from dan.paths.landing import PUBLISHED_FILE
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def accepted_publications(
    ports: LandingPorts, team: Team, recorded: dict[str, str] | None, current: dict[str, str]
) -> None:
    from dan.landing.positions.clear_void_squash_ref import clear_void_squash_ref
    from dan.landing.publication.close_docs_after_publish import close_docs_after_publish

    base = team.m.get("base", "main")
    target = current.get(f"refs/heads/{base}", "")
    old = (recorded or {}).get(f"refs/heads/{base}", "")
    if not target or target == old:
        return
    refuse_stale_checkout_after_move(ports, team, old, target)
    published = {row.get("change_id") for row in published_rows(ports, team)}
    wrote_row = False
    members = []
    for commit in _first_parent_line(ports, team.repo, old, target):
        squash = landed_squash(ports, team.repo, commit)
        rec = squash or hotfix_commit(ports, team, commit)
        if rec["change_id"] in published:
            continue
        if squash:
            rec = {**squash, "changed": first_parent_paths(ports, team.repo, squash["commit"])}
            if member := _accepted_member(ports, team, squash):
                members.append(member)
        published.add(rec["change_id"])
        row = ports.published_row(rec, target, team.repo)
        append_row(ports.files, team.dir / PUBLISHED_FILE, row)
        wrote_row = True
        ports.output(f"published {rec['change_id']} to {base} at {target} (accept-positions)")
        queue_docs_job(ports, team, rec, target, row)
        ports.close_published_fixes(team, rec["change_id"], target, rec["commit"])
        file_squash_fix_forwards(ports, team, team.repo, rec, row)
        _clear_squash_ref(ports, str(team.repo), rec)
        clear_void_squash_ref(ports, team, rec["zone"], rec["commit"], "accept-positions")
        if squash:
            clear_request_squashes(ports, team, squash["commit"])
    end_landed_sets(ports, team, members)
    if wrote_row:
        close_docs_after_publish(ports, team)


def _accepted_member(ports: LandingPorts, team: Team, squash: dict) -> dict | None:
    import dan.landing.publication.followups as publication_followups
    from dan.landing.folders.membership import zone_set

    zone = squash["zone"]
    record = zone_set(ports, team, zone)
    if record is None:
        return None
    wos = publication_followups.squash_wos(ports, team.repo, squash["commit"])
    if any(names_request(record["members"], zone, wo) for wo in wos or []):
        return {"zone": zone, "v55_set": record["name"]}
    return None


def _first_parent_line(ports: LandingPorts, repo: Path, old: str, target: str) -> list[str]:
    """The commits on target's first-parent line after old, oldest first; [target] when old is missing or is not
    an ancestor of target."""
    if old and git(ports, repo, "merge-base", "--is-ancestor", old, target, check=False).returncode == 0:
        return git(ports, repo, "rev-list", "--first-parent", "--reverse", f"{old}..{target}").stdout.split()
    return [target]


def _clear_squash_ref(ports: LandingPorts, repo: str, rec: dict) -> None:
    ref = f"refs/wuji/squash/{rec['zone'].removeprefix('zone/')}"
    try:
        if ports.git_history.refs(repo, (ref,)).get(ref) == rec["commit"]:
            ports.git_history.update_ref(
                repo, ref, None, expected=rec["commit"], reason=f"{rec['change_id']} published (accept-positions)"
            )
    except Exception as error:
        ports.emit(f"accept-positions: could not clear {ref}: {error!r}", file=ports.stderr())

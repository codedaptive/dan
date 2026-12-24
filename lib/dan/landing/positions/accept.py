"""accept-positions writes PUBLISHED_FILE rows for landings base reached outside this tool and ends the
landing sets those publications complete, as publish does."""

from __future__ import annotations

from pathlib import Path

from dan.landing.documents.queue import queue_docs_job
from dan.landing.findings.squash import file_squash_fix_forwards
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
    """When base moves, give each landed squash or hand hotfix on base's
    first-parent line from the recorded base (exclusive) to the new base, oldest first, the row publish_landing
    gives it (published_row, appended to PUBLISHED_FILE), print `published <change_id> to <base> at <target>
    (accept-positions)` and end the landing sets the publication completes, as publish does.
    Close the findings it fixes (close_published_fixes). File the squash's FIX-FORWARD lines
    and clear the zone's squash ref if it points to that squash or a void rework. A recorded base that is missing or
    not an ancestor of the new base reads only the new base commit. A change already in PUBLISHED_FILE gets no
    second row. A hotfix uses its commit SHA as the change ID. Every accepted row queues a docs job with the files its
    commit changes against its first parent (queue_docs_job), except the docs seat's own squash. Callers hold the
    landing lock."""
    from dan.landing.positions.clear_void_squash_ref import clear_void_squash_ref
    from dan.landing.publication.end_published_set import end_published_set

    base = team.m.get("base", "main")
    target = current.get(f"refs/heads/{base}", "")
    old = (recorded or {}).get(f"refs/heads/{base}", "")
    if not target or target == old:
        return
    refuse_stale_checkout_after_move(ports, team, old, target)
    published = {row.get("change_id") for row in published_rows(ports, team)}
    for commit in _first_parent_line(ports, team.repo, old, target):
        squash = landed_squash(ports, team.repo, commit)
        rec = squash or hotfix_commit(ports, team, commit)
        if rec["change_id"] in published:
            continue
        if squash:
            rec = {**squash, "changed": first_parent_paths(ports, team.repo, squash["commit"])}
        published.add(rec["change_id"])
        row = ports.published_row(rec, target, team.repo)
        append_row(ports.files, team.dir / PUBLISHED_FILE, row)
        ports.output(f"published {rec['change_id']} to {base} at {target} (accept-positions)")
        end_published_set(ports, team, rec["zone"])
        queue_docs_job(ports, team, rec, target, row, team.repo)
        ports.close_published_fixes(team, rec["change_id"], target, rec["commit"])
        file_squash_fix_forwards(ports, team, team.repo, rec, row)
        _clear_squash_ref(ports, str(team.repo), rec)
        clear_void_squash_ref(ports, team, rec["zone"], rec["commit"], "accept-positions")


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

from __future__ import annotations

import re
from pathlib import Path

from dan.landing.land_files import (
    FIXES_FILE,
)
from dan.landing.queue.followups import close_slow_followups, load_slow_tests
from dan.landing.review.findings import FindingsLock, find_finding, update_finding
from dan.landing.review.fixes import commit_fix_ids, commit_only_changes, read_fixes
from dan.landing.shared.commands import git, now
from dan.landing.shared.records import save_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file


def close_fixes(
    ports: LandingPorts, team: Team, change_id: str, target: str, squash: str | None = None
) -> list[str]:
    """At the publish of change_id, or a later publish's retry of its leftover entry: read its entry in FIXES_FILE
    (under FindingsLock, a squash may record fixes at the same time; released before update_finding and
    close_slow_followups take it), close the published squash's open findings and their
    slow#N slow-tests follow-ups (_close_slow). Each id not closed is one stderr line with its reason and stays in
    the file for the next retry. Only once every close has returned does _drop_entry take the closed ids out of the
    file, so a raise propagates and leaves the entry stored.
    Returns the finding IDs it closed, then the slow#N IDs this change closed, in entry order. No file or no entry: []
    and no write."""
    path = team.dir / FIXES_FILE
    if not is_file(path, ports=ports):
        return []
    with FindingsLock(team, ports=ports):
        record = read_fixes(ports.files, path)
    fixes = _eligible(ports, team, record, change_id, target, squash)
    if not fixes:
        return []
    closed, already, reasons = _sort_findings(ports, team, change_id, fixes)
    for fid in closed:
        update_finding(team, fid, state="closed", fixed_by=change_id, closed=now(ports), ports=ports)
    slow_closed, slow_reasons = _close_slow(ports, team, change_id, fixes)
    closed += slow_closed
    reasons.update(slow_reasons)
    done = {*closed, *already}
    for fid in dict.fromkeys(fixes):
        if fid not in done:
            ports.emit(f"finding {fid} fixed by {change_id} not closed: {reasons[fid]}", file=ports.stderr())
    _drop_entry(ports, team, path, change_id, squash, fixes, done)
    return closed


def _sort_findings(
    ports: LandingPorts, team: Team, change_id: str, fixes: list[str]
) -> tuple[list[str], list[str], dict[str, str]]:
    """The finding ids in fixes, slow#N ids left out: the open ones, those change_id closed before (a retry after a
    partial close), and the reason each other one cannot be closed."""
    to_close, already, reasons = [], [], {}
    for fid in fixes:
        if re.fullmatch(r"slow#\d+", fid):
            continue
        try:
            finding = find_finding(team, fid, ports=ports)
        except (OSError, ValueError) as error:
            reasons[fid] = f"unreadable: {error}"
            continue
        if finding is None:
            reasons[fid] = "missing"
        elif finding.get("state") == "open":
            to_close.append(fid)
        elif finding.get("state") == "closed" and finding.get("fixed_by") == change_id:
            already.append(fid)
        else:
            reasons[fid] = f"not open ({finding.get('state')})"
    return to_close, already, reasons


def _eligible(
    ports: LandingPorts, team: Team, record: dict[str, list[str]], change_id: str, target: str, squash: str | None
) -> list[str]:
    """Prefer the exact landed snapshot over fixes added by a later rework of the same change.
    A move can leave only the READY snapshot, which need not be an ancestor of the published tip.
    Without a known squash (old journal rows), require ancestry for versioned fixes."""
    fixes = record.get(change_id, [])
    snapshot = record.get(f"commit/{squash}") if squash else None
    if snapshot is not None:
        other_versions = commit_fix_ids(record).difference(snapshot)
        eligible = [fid for fid in fixes if fid not in other_versions]
        return list(dict.fromkeys(eligible + snapshot))
    if not fixes:
        aliases = commit_only_changes(ports, team, record)
        fixes = list(dict.fromkeys(fid for key, cid in aliases.items() if cid == change_id for fid in record[key]))
    if squash:
        return fixes
    pending = set(fixes)
    named, landed = set(), set()
    for key, ids in record.items():
        if not key.startswith("commit/") or pending.isdisjoint(ids):
            continue
        named.update(ids)
        sha = key.removeprefix("commit/")
        if git(ports, team.repo, "merge-base", "--is-ancestor", sha, target, check=False).returncode == 0:
            landed.update(ids)
    return [fid for fid in fixes if fid not in named or fid in landed]


def _close_slow(
    ports: LandingPorts, team: Team, change_id: str, fixes: list[str]
) -> tuple[list[str], dict[str, str]]:
    """Closes the slow#N ids in fixes through close_slow_followups, once, by change_id, and returns those whose
    follow-up, read after the close, is closed by change_id, in entry order, and the reason each other one is not:
    missing, or not open with its state. No slow#N id: nothing and no call."""
    slow = [fid for fid in fixes if re.fullmatch(r"slow#\d+", fid)]
    if not slow:
        return [], {}
    close_slow_followups(team, {"wo": change_id, "slow_fixes": slow}, now(ports), ports=ports)
    items = {x.get("id"): x for x in load_slow_tests(team, ports=ports)}
    closed, reasons = [], {}
    for fid in slow:
        item = items.get(fid)
        if item is None:
            reasons[fid] = "missing"
        elif item.get("state") == "closed" and item.get("closed_by") == change_id:
            closed.append(fid)
        else:
            reasons[fid] = f"not open ({item.get('state')})"
    return closed, reasons


def _drop_entry(
    ports: LandingPorts, team: Team, path: Path, change_id: str, squash: str | None, fixes: list[str], done: set[str]
) -> None:
    """Remove only the done IDs, preserving unclosed ones, concurrent additions and unrelated commit-only squashes.
    When the change keeps IDs, the landed squash keeps a snapshot of the unclosed fixes, empty when all closed, so
    this publication's retries take those and not later rework."""
    with FindingsLock(team, ports=ports):
        record = read_fixes(ports.files, path)
        changed = False
        for key, ids in list(record.items()):
            if key != change_id and not key.startswith("commit/"):
                continue
            if done.isdisjoint(ids):
                continue
            changed = True
            rest = [fid for fid in ids if fid not in done]
            if rest:
                record[key] = rest
            else:
                del record[key]
        if changed:
            if squash and change_id in record:
                record.setdefault(f"commit/{squash}", [fid for fid in record[change_id] if fid in fixes])
            save_record(ports, path, record)

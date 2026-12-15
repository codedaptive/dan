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
    slow#N slow-tests follow-ups (_close_slow). Only once every close has returned does _drop_entry take the entry's
    ids out of the file, so a raise propagates and leaves the entry stored.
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
    closed = [
        fid
        for fid in fixes
        if not re.fullmatch(r"slow#\d+", fid) and (find_finding(team, fid, ports=ports) or {}).get("state") == "open"
    ]
    for fid in closed:
        update_finding(team, fid, state="closed", fixed_by=change_id, closed=now(ports), ports=ports)
    closed += _close_slow(ports, team, change_id, fixes)
    _drop_entry(ports, team, path, change_id, squash, fixes)
    return closed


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


def _close_slow(ports: LandingPorts, team: Team, change_id: str, fixes: list[str]) -> list[str]:
    """Closes the slow#N ids in fixes through close_slow_followups, once, by change_id, and returns those whose
    follow-up, read after the close, is closed by change_id, in entry order. No slow#N id: [] and no call."""
    slow = [fid for fid in fixes if re.fullmatch(r"slow#\d+", fid)]
    if not slow:
        return []
    close_slow_followups(team, {"wo": change_id, "slow_fixes": slow}, now(ports), ports=ports)
    mine = {
        x.get("id")
        for x in load_slow_tests(team, ports=ports)
        if x.get("state") == "closed" and x.get("closed_by") == change_id
    }
    return [fid for fid in slow if fid in mine]


def _drop_entry(
    ports: LandingPorts, team: Team, path: Path, change_id: str, squash: str | None, fixes: list[str]
) -> None:
    """Remove only the processed IDs, preserving concurrent additions and unrelated commit-only squashes."""
    with FindingsLock(team, ports=ports):
        record = read_fixes(ports.files, path)
        done = set(fixes)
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
            # An empty landed snapshot keeps later rework out of this publication's retries.
            if squash and change_id in record:
                record.setdefault(f"commit/{squash}", [])
            save_record(ports, path, record)

"""SQUASH HELD: a [land] v5.5 squash out, not approved and untouched for _HELD_H hours (Bob's Q-stall-alarm (a),
Orc-Codeteam-jj #3437).

A squash Kong never answers leaves nothing behind in land/, so nobody hears of it. The squash is read from the zone's
S-2 record in the repo's git folder, <repo>/.git (written by codeteam-land's squash, removed by withdraw), and judged
against codeteam-land's records in land/, as data: no VCS command inside the loop's tick, and no import of another
zone's code.
The line carries the touch time, never an age, so patrol.record (which compares whole lines) reports it once per
touch and again only when its waits text changes.
"""
import json
import os
from pathlib import Path
from urllib.parse import unquote

from dan.model.errors import TextError
from dan.model.history import SQUASH_COMMIT_PREFIX, SQUASH_PREFIX
from dan.team.entries import directory, entries
from dan.timefmt.epoch import iso_epoch
from dan.timefmt.stamp import stamp

_HELD_H = 2             # as long as patrol.review_waits.REVIEW_WAIT_H: a review unanswered this long is worth asking about


def _published(files, land_dir):
    # The change IDs in v55-published.jsonl; a bad or blank row is skipped.
    out = set()
    try:
        lines = files.read_text((land_dir / "v55-published.jsonl")).splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            out.add(json.loads(line)["change_id"])
        except (ValueError, TypeError, KeyError):
            continue
    return out


def _approvals(files, land_dir):
    # approvals/*.json as zone -> the commit IDs of its unpublished records, and the (zone, commit_id) pairs land marked
    # published once base moved onto them; an unreadable, non-object or zone-less (old change-ID) record is skipped.
    approved, on_base = {}, set()
    for p in entries(files, (land_dir / "approvals"), "*.json"):
        try:
            rec = json.loads(files.read_text(p))
        except (OSError, ValueError):
            continue
        if isinstance(rec, dict) and "zone" in rec:
            if rec.get("published") is True:
                on_base.add((rec.get("zone"), rec.get("commit_id")))
            else:
                approved.setdefault(rec.get("zone"), set()).add(rec.get("commit_id"))
    return approved, on_base


def _landing(files, land_dir):
    # The change IDs waiting for a verdict in v55-landing.json: each member's of a batch record (land_batch writes
    # {"batch": [...]} with no change ID of its own), else the record's own; empty when unreadable or neither.
    try:
        rec = json.loads(files.read_text((land_dir / "v55-landing.json")))
    except (OSError, ValueError):
        return set()
    if not isinstance(rec, dict):
        return set()
    rows = rec["batch"] if isinstance(rec.get("batch"), list) else [rec]
    return {m["change_id"] for m in rows if isinstance(m, dict) and "change_id" in m}


def _commit(files, records_dir, suffix, cid):
    # The commit ID in the sibling commit record (share/codeteam_jj_record_commit.py's "<change_id> <commit_id>" line)
    # when it is readable and names the same change ID; else None, and the squash is matched by zone only.
    try:
        words = files.read_text((records_dir / f"{SQUASH_COMMIT_PREFIX}{suffix}")).split()
    except (OSError, TextError):
        return None
    return words[1] if len(words) == 2 and words[0] == cid else None


def _records(files, records_dir):
    # (zone, change ID, mtime, commit ID or None) per S-2 record file, by file name; blank or unreadable records are
    # skipped. The commit record shares the S-2 record's raw file-name suffix (the quoted "zone/<zone>").
    try:
        paths = sorted(entries(files, records_dir, SQUASH_PREFIX + "*"))
    except OSError:
        return []
    out = []
    for p in paths:
        try:
            if not files.info(p).is_file:
                continue
            cid, mtime = files.read_text(p).strip(), files.info(p).mtime
        except (OSError, TextError):
            continue
        if cid:
            suffix = p.name[len(SQUASH_PREFIX):]
            out.append((unquote(suffix).removeprefix("zone/"), cid, mtime, _commit(files, records_dir, suffix, cid)))
    return out


def _sent_back(files, land_dir, cid):
    # (time as written, its timestamp, number of findings) from sent-back/<cid>.json, or None when unreadable.
    try:
        rec = json.loads(files.read_text((land_dir / "sent-back" / f"{cid}.json")))
        return rec["time"], iso_epoch(rec["time"]), len(rec.get("findings") or [])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def _approved(approved, zone, commit):
    # At the squash's commit when its commit record gave one; else any unpublished approval of the zone.
    return commit in approved.get(zone, ()) if commit else zone in approved


def _waits(back, zone_commits, commit):
    # What the held squash waits on: Kong's send-back first, then an approval of the zone at another commit.
    if back:
        return (f"sent back by Kong at {back[0]} with {back[2]} finding(s); waits on the zone to fix them and "
                "squash again")
    others = sorted(c for c in zone_commits if c is not None)
    if commit and others:
        return (f"approved at {', '.join(others)}, not at its commit {commit}; waits on codeteam-land approve to keep "
                f"that approval, or on Kong's review of {commit}")
    return "waits on Kong's review (no approval or send-back recorded)"


def squash_held(files, land_dir: str | os.PathLike[str], records_dir: str | os.PathLike[str], now: float,
                hours: float = _HELD_H) -> list[str]:
    """One line per zone squash recorded in records_dir that land_dir does not show as published, withdrawn, approved
    or landing, and whose newest touch (the record's mtime or Kong's send-back) is at least `hours` old. Its commit is
    the one _commit reads. Approved: an approval file named by its change ID, or an unpublished approval of its zone
    at its commit (with no commit, at any). Published: its change ID in v55-published.jsonl, or its zone's approval at
    its commit marked published (land marks it when base moves onto the commit). Withdrawn matches by change ID;
    landing, by the waiting record's change ID or any of its batch members'.

    Two gaps: (1) with no usable commit record the match is by zone only: an approval at an earlier commit of the zone
    hides the squash, and, as the published mark is matched by commit (an old-form approval is never marked), a
    published squash reports until its v55-published.jsonl row is written. (2) land's kept_approval (an unchanged diff,
    or only Kong's recorded fix, since the approved commit) needs a diff of the two commits, which this check does not
    run, so it is not read here: a squash whose earlier-commit approval land would keep shows held until it is
    re-recorded at its commit (codeteam-land approve, or land's check at landing); its line, unless sent back, names
    the zone's approved commits and its own."""
    land_dir, records_dir = Path(land_dir), Path(records_dir)
    if not directory(files, land_dir):
        return []
    published, landing, (approved, on_base) = _published(files, land_dir), _landing(files, land_dir), _approvals(files, land_dir)
    out = []
    for zone, cid, mtime, commit in _records(files, records_dir):
        if (cid in published or (commit and (zone, commit) in on_base) or _approved(approved, zone, commit)
                or cid in landing or files.exists((land_dir / "withdrawn" / f"{cid}.json"))
                or files.exists((land_dir / "approvals" / f"{cid}.json"))):
            continue
        back = _sent_back(files, land_dir, cid)
        touched = max(mtime, back[1]) if back else mtime
        if now - touched < hours * 3600:
            continue
        since = stamp(touched)
        out.append(f"{zone}: SQUASH HELD {cid}, out and not approved, untouched since {since}: "
                   f"{_waits(back, approved.get(zone, ()), commit)}. "
                   "Find out why; codeteam does not ask again.")
    return out

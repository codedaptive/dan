"""SQUASH HELD: a [land] v5.5 squash out, not approved and untouched for _HELD_H hours (Bob's Q-stall-alarm (a),
Orc-Codeteam-jj #3437, D5539).

A squash Kong never answers leaves nothing behind in land/, so nobody hears of it. The squash is read from the zone's
S-2 record in <repo>/.jj (written by share/codeteam_jj.py's squash, removed by withdraw) and judged against
codeteam-land's records in land/, as data: no jj call inside the loop's tick, and no import of another zone's code.
The line carries the touch time, never an age, so patrol.record reports it once per touch.
"""
import datetime as dt
import json
import os
from pathlib import Path
from urllib.parse import unquote

_HELD_H = 2             # as long as patrol.review_waits.REVIEW_WAIT_H: a review unanswered this long is worth asking about
_PREFIX = "codeteam-squash-"


def _published(land_dir):
    # The change IDs in v55-published.jsonl; a bad or blank row is skipped.
    out = set()
    try:
        lines = (land_dir / "v55-published.jsonl").read_text().splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            out.add(json.loads(line)["change_id"])
        except (ValueError, TypeError, KeyError):
            continue
    return out


def _approved_zones(land_dir):
    # The zones with an unpublished approval record in approvals/*.json (keyed by commit ID, carrying its zone); a file
    # that cannot be read, is not JSON, is not an object or has no zone (an old change-ID record) is skipped. glob
    # yields nothing for a missing folder.
    out = set()
    for p in (land_dir / "approvals").glob("*.json"):
        try:
            rec = json.loads(p.read_text())
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        if isinstance(rec, dict) and "zone" in rec and rec.get("published") is not True:
            out.add(rec.get("zone"))
    return out


def _landing(land_dir):
    # The change ID of the landing waiting for its verdict, or None.
    try:
        return json.loads((land_dir / "v55-landing.json").read_text())["change_id"]
    except (OSError, ValueError, TypeError, KeyError):
        return None


def _records(jj_dir):
    # (zone, change ID, mtime) per S-2 record file, by file name; blank or unreadable records are skipped.
    try:
        files = sorted(p for p in jj_dir.iterdir() if p.name.startswith(_PREFIX))
    except OSError:
        return []
    out = []
    for p in files:
        try:
            if not p.is_file():
                continue
            cid, mtime = p.read_text().strip(), p.stat().st_mtime
        except (OSError, UnicodeDecodeError):
            continue
        if cid:
            out.append((unquote(p.name[len(_PREFIX):]).removeprefix("zone/"), cid, mtime))
    return out


def _sent_back(land_dir, cid):
    # (time as written, its timestamp, number of findings) from sent-back/<cid>.json, or None when unreadable.
    try:
        rec = json.loads((land_dir / "sent-back" / f"{cid}.json").read_text())
        return rec["time"], dt.datetime.fromisoformat(rec["time"]).timestamp(), len(rec.get("findings") or [])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None


def squash_held(land_dir: str | os.PathLike[str], jj_dir: str | os.PathLike[str], now: float,
                hours: float = _HELD_H) -> list[str]:
    """One line per zone squash recorded in jj_dir that land_dir does not show as published, withdrawn, approved or
    landing, and whose newest touch (the record's mtime or Kong's send-back) is at least `hours` old. Approved means an
    unpublished approval record of the squash's zone, or an approval file named by the squash's change ID; published,
    withdrawn and landing are matched by change ID. The S-2 record holds no commit, so an approval at an earlier commit
    of the zone's squash counts here too, though land refuses that squash at landing unless it keeps that approval
    (kept_approval)."""
    land_dir, jj_dir = Path(land_dir), Path(jj_dir)
    if not land_dir.is_dir():
        return []
    published, landing, approved = _published(land_dir), _landing(land_dir), _approved_zones(land_dir)
    out = []
    for zone, cid, mtime in _records(jj_dir):
        if (cid in published or cid == landing or zone in approved
                or (land_dir / "withdrawn" / f"{cid}.json").exists()
                or (land_dir / "approvals" / f"{cid}.json").exists()):
            continue
        back = _sent_back(land_dir, cid)
        touched = max(mtime, back[1]) if back else mtime
        if now - touched < hours * 3600:
            continue
        waits = (f"sent back by Kong at {back[0]} with {back[2]} finding(s); waits on the zone to fix them and "
                 "squash again" if back else "waits on Kong's review (no approval or send-back recorded)")
        since = dt.datetime.fromtimestamp(touched).astimezone().isoformat(timespec="seconds")
        out.append(f"{zone}: SQUASH HELD {cid}, out and not approved, untouched since {since}: {waits}. "
                   "Find out why; codeteam does not ask again.")
    return out

"""Show current local test records, or on a Jin team Jin's proven answer for the worktree."""
import datetime as dt
import json
from pathlib import Path

from dan.zone.code_hash import code_hash
from dan.zone.constants import PASSING
from dan.zone.jin_team import jin_team
from dan.zone.ccjin_proven import ccjin_proven
from dan.zone.record_current import record_current
from dan.zone.snapshot import snapshot
from dan.zone.storage import matches


def cmd_test_status(args, *, ports):
    root = Path(ports.git.root(str(ports.cwd)))
    if jin_team(ports.env, ports=ports):
        return ccjin_proven(root, args, ports=ports)
    recs = sorted(matches(root, ".test-record*.json", ports=ports), key=lambda p: ports.files.info(p).mtime, reverse=True)
    if not recs:
        print("no record: run make zone-test or make zone-test-one")
        return 2
    snap = snapshot(root, ports=ports); cur = code_hash(root, None, snap, ports=ports); current = []
    for path in recs:
        try: rec = json.loads(ports.files.read_text(path))
        except Exception: continue
        when = dt.datetime.fromisoformat(rec["time"]).strftime("%m-%d %H:%M")
        what = rec.get("key") or "zone suite"
        fresh = record_current(root, rec, snap, cur, ports=ports)
        print(f"{rec['result']:7s} {when}  {'matches current code' if fresh else 'stale (code changed since)'}  {what}")
        for l in rec.get("counts") or []: print(f"          {l}")
        if fresh:
            current.append(rec["result"])
            if rec["result"] not in PASSING:
                for l in (rec.get("tail") or [])[-20:]: print(f"          | {l}")
        if rec.get("log"): print(f"          full output: {path.with_name(rec['log'])}")
    if not current: return 2
    return 1 if any(r not in PASSING for r in current) else 0

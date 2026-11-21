"""zone-tool test-status: every test record in this worktree and whether it matches the current code."""
import datetime as dt
import json

from zone_tool.code_hash import code_hash
from zone_tool.constants import PASSING
from zone_tool.record_current import record_current
from zone_tool.snapshot import snapshot
from zone_tool.top import top


def cmd_test_status(args):
    """Every test record in this worktree (the zone suite's and each keyed run's): result, time, whether it matches
    the current code, its counts, and for a current failure its last lines. Exit 0 all current PASS or NO TESTS,
    1 any current failure (FAIL, HUNG, TIMEOUT, BROKEN), 2 none current."""
    root = top()
    recs = sorted(root.glob(".test-record*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not recs:
        print("no record: run make zone-test or make zone-test-one")
        return 2
    snap = snapshot(root); cur = code_hash(root, None, snap); current = []
    for path in recs:
        try: rec = json.loads(path.read_text())
        except Exception: continue
        when = dt.datetime.fromisoformat(rec["time"]).strftime("%m-%d %H:%M")
        what = rec.get("key") or "zone suite"
        fresh = record_current(root, rec, snap, cur)
        print(f"{rec['result']:7s} {when}  {'matches current code' if fresh else 'stale (code changed since)'}  {what}")
        for l in rec.get("counts") or []: print(f"          {l}")
        if fresh:
            current.append(rec["result"])
            if rec["result"] not in PASSING:
                for l in (rec.get("tail") or [])[-20:]: print(f"          | {l}")
        if rec.get("log"): print(f"          full output: {path.with_name(rec['log'])}")
    if not current: return 2
    return 1 if any(r not in PASSING for r in current) else 0

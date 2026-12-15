"""zone-tool test-status: every test record in this worktree and whether it matches the current code, or on a ccjin
team ccjin's status."""
import datetime as dt
import json
from pathlib import Path

from dan.model.errors import GitError, ProcessError
from dan.zone.code_hash import code_hash

# The results a reader counts as passing. NO TESTS (a run that ran no test) fails nothing: zit reads it as "none" and
# fails only a run that could not start (S-34). It is a result of its own because a zone folder missing its crates
# recorded PASS with no test run (wo-zone-v55-zit-runs-zits).
from dan.zone.constants import PASSING
from dan.zone.jin_team import jin_version
from dan.zone.lane_jin_checks import lane_jin_checks
from dan.zone.nameless_lane import nameless_lane
from dan.zone.no_checks_line import no_checks_line
from dan.zone.proof import proven
from dan.zone.record_current import record_current
from dan.zone.snapshot import snapshot
from dan.zone.storage import matches


def cmd_test_status(args, *, ports):
    """Every test record in this worktree (the zone suite's and each keyed run's): result, time, whether it matches
    the current code, its counts, and for a current failure its last lines. Exit 0 all current PASS or NO TESTS,
    1 any current failure (FAIL, HUNG, TIMEOUT, BROKEN), 2 none current.
    Jin 2 reads proven at the resolved revision (default HEAD). Jin 1 runs `ccjin status <args>`
    (ZONE_CCJIN, else ccjin on PATH), its plain answer passed
    through to stdout; its exit 0 and 1 are kept, any other is 2. With no args on a lane listing jin_checks, or the
    orc zone listing orchestrator_jin_checks (lane_jin_checks), the args are every id it lists: unit, zone,
    integration, then validation, each once; a lane or the orc zone listing no id exits 2 with one line saying so,
    since a bare `ccjin status` would select every check. With no args on a nameless lane (nameless_lane: a
    jin_checks table but no name), it exits 2 without calling ccjin; lane_jin_checks's stderr line naming the lane's
    owns is the one line of output. A session with no lane entry and no orc table runs a bare `ccjin status`. A ccjin that cannot start (OSError) exits 2 with one line naming ccjin and the error."""
    root = Path(ports.git.root(str(ports.cwd)))
    version = jin_version(ports.env, ports=ports)
    if version == 2:
        revision = args[0] if args else "HEAD"
        try:
            commit = ports.git.resolve(str(root), f"{revision}^{{commit}}")
        except GitError:
            print(f"test-status: not proven at {revision}")
            return 2
        return proven(root, commit, status=True, ports=ports)
    if version == 1:
        found = lane_jin_checks(ports.env, ports=ports)
        if not args and found is None and nameless_lane(ports.env, ports=ports):
            return 2
        if not args and found:
            name, checks = found
            levels = ("unit", "zone", "integration", "validation")
            args = list(dict.fromkeys(i for level in levels for i in checks.get(level, [])))
            if not args:
                print(no_checks_line(name), flush=True)
                return 2
        try:
            rc = ports.jin.display(root, ("status", *args), env=ports.env)
        except ProcessError as err:
            print(f"ccjin could not start: {err}", flush=True)
            return 2
        return rc if rc in (0, 1) else 2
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

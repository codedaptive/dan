"""zone-tool covered: whether the code as it stands is tested."""
import json
from pathlib import Path

from dan.model.errors import JinError
from dan.zone._zone_dir import _zone_dir
from dan.zone.code_hash import code_hash
from dan.zone.constants import PASSING
from dan.zone.jin_team import jin_team
from dan.zone.record_skipped_pass import record_skipped_pass
from dan.zone.storage import matches


def cmd_covered(args, *, ports):
    root = Path(ports.git.root(str(ports.cwd)))
    if jin_team(ports.env, ports=ports):
        return _registrations(root, ports)
    passed, failed, stale, skipped = _tally(root, ports)
    if failed:
        print("not covered: on this exact code, " + "; ".join(failed))
        return 1
    if not passed:
        print("not covered: no test record matches this exact code"
              + (f" ({stale} older record(s) are for code before the last change or merge)" if stale else "")
              + (f" ({skipped} record(s) on this exact code skipped tests and prove nothing)" if skipped else ""))
        return 1
    print("covered: on this exact code: " + "; ".join(passed))
    return 0


def _tally(root, ports):
    here = code_hash(root, ports=ports)
    passed, failed, stale, skipped = [], [], 0, 0
    for path in sorted(matches(root, ".test-record*.json", ports=ports)):
        try:
            rec = json.loads(ports.files.read_text(path))
        except (OSError, ValueError):
            continue
        name = rec.get("key") or "zone suite"
        if rec.get("hash") != here:
            stale += 1
        elif record_skipped_pass(rec):
            skipped += 1
        elif rec.get("result") in PASSING:
            passed.append(f"{name} ({rec['result']})")
        else:
            failed.append(f"{name} ({rec.get('result')})")
    return passed, failed, stale, skipped


def _registrations(root, ports):
    paths = ports.git.files(str(root), paths=(_zone_dir(ports=ports),))
    try:
        rows = ports.jin.tests_for(root, paths, env=ports.env)
    except JinError as error:
        print(f"not covered: ccjin tests-for cannot answer: {error}")
        return 2
    if not rows:
        print("not covered: no test is registered on this exact code")
        return 1
    bad = [f"{row['test']} ({row['outcome']})" for row in rows if row["outcome"] != "pass"]
    if bad:
        print("not covered: on this exact code, " + "; ".join(bad))
        return 1
    print(f"covered: on this exact code: {len(rows)} tests pass")
    return 0

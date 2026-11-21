"""zone-tool covered: whether the code as it stands is tested."""
import json

from zone_tool.code_hash import code_hash
from zone_tool.cmd_test_status import PASSING
from zone_tool.top import top


def cmd_covered(args):
    """zone-tool covered: is the code as it stands tested? Exit 0 when at least one
    record (the zone suite's or a keyed one) PASSed, or ran no test (NO TESTS), on exactly
    this code and none recorded on it failed, printing each such record with its own result so a
    NO TESTS never reads as PASS; exit 1 otherwise, naming what is missing. push-up runs it
    on the tree it is about to push (TF1, 2026-10-25: a record for the tree before
    an exchange merge passed for the merged tree, and 22 red tests sat on exchange)."""
    root = top()
    here = code_hash(root)
    passed, failed, stale = [], [], 0
    for path in sorted(root.glob(".test-record*.json")):
        try:
            rec = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        name = rec.get("key") or "zone suite"
        if rec.get("hash") != here:
            stale += 1
        elif rec.get("result") in PASSING:
            passed.append(f"{name} ({rec['result']})")
        else:
            failed.append(f"{name} ({rec.get('result')})")
    if failed:
        print("not covered: on this exact code, " + "; ".join(failed))
        return 1
    if not passed:
        print("not covered: no test record matches this exact code"
              + (f" ({stale} older record(s) are for code before the last change or merge)" if stale else ""))
        return 1
    print("covered: on this exact code: " + "; ".join(passed))
    return 0

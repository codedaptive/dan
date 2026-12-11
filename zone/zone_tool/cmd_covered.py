"""zone-tool covered: whether the code as it stands is tested."""
import json
import os

from zone_tool._zone_dir import _zone_dir
from zone_tool.ccjin_json import ccjin_json
from zone_tool.ccjin_selector import ccjin_selector
from zone_tool.code_hash import code_hash
from zone_tool.cmd_test_status import PASSING
from zone_tool.jin_team import jin_team
from zone_tool.top import top


def cmd_covered(args):
    """zone-tool covered: is the code as it stands tested? Exit 0 when at least one
    record (the zone suite's or a keyed one) PASSed, or ran no test (NO TESTS), on exactly
    this code and none recorded on it failed, printing each such record with its own result so a
    NO TESTS never reads as PASS; exit 1 otherwise, naming what is missing. push-up runs it
    on the tree it is about to push (TF1, 2026-10-25: a record for the tree before
    an exchange merge passed for the merged tree, and 22 red tests sat on exchange).
    On a ccjin team (jin_team) ccjin answers instead (_jin_covered); on a lane listing jin_checks, by its unit ids."""
    root = top()
    if jin_team(os.environ):
        return _jin_covered(root)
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


# The verdicts that leave the code not covered; unproven (no receipt for this code) only fails to count as covered.
NOT_COVERED = ("failed", "hung", "broken", "disputed", "not available")


def _jin_covered(root):
    """`ccjin status --level unit <the lane's zone>`: exit 0, printing `covered: ...`, when at least one check is
    proven and none is failed, hung, broken, disputed or not available; else exit 1 with `not covered: ...` naming
    them (or saying none is proven). On a lane listing jin_checks, or the orc zone listing orchestrator_jin_checks,
    its unit ids select (ccjin_selector); one listing none exits 2 after the selector's line, and a nameless lane
    (nameless_lane: jin_checks but no name) exits 2 after lane_jin_checks's stderr line.
    A folder zone with no own unit checks (folder_zone_checks) has none proven: exit 1, with no ccjin call."""
    words = ccjin_selector(os.environ, root, _zone_dir(), "unit")
    if words is None:
        return 2
    if not words:
        print("not covered: no unit check is proven on this exact code")
        return 1
    checks = ccjin_json(root, ["status", "--level", "unit", *words]).get("checks", [])
    bad = [f"{c['id']} ({c['verdict']})" for c in checks if c["verdict"] in NOT_COVERED]
    proven = [f"{c['id']} (proven)" for c in checks if c["verdict"] == "proven"]
    if bad:
        print("not covered: on this exact code, " + "; ".join(bad))
        return 1
    if not proven:
        print("not covered: no unit check is proven on this exact code")
        return 1
    print("covered: on this exact code: " + "; ".join(proven))
    return 0

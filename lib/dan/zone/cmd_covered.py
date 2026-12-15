"""zone-tool covered: whether the code as it stands is tested."""
import json
from pathlib import Path

from dan.model.errors import JinError
from dan.zone._zone_dir import _zone_dir
from dan.zone.ccjin_json import ccjin_json
from dan.zone.ccjin_selector import ccjin_selector
from dan.zone.code_hash import code_hash
from dan.zone.constants import PASSING
from dan.zone.jin_team import jin_version
from dan.zone.storage import matches


def cmd_covered(args, *, ports):
    """zone-tool covered: is the code as it stands tested? Exit 0 when at least one
    record (the zone suite's or a keyed one) PASSed, or ran no test (NO TESTS), on exactly
    this code and none recorded on it failed, printing each such record with its own result so a
    NO TESTS never reads as PASS; exit 1 otherwise, naming what is missing. push-up runs it
    on the tree it is about to push (TF1, 2026-10-25: a record for the tree before
    an exchange merge passed for the merged tree, and 22 red tests sat on exchange).
    Jin 2 checks registrations on the zone's tracked files. Jin 1 reads unit receipts (_jin_covered)."""
    root = Path(ports.git.root(str(ports.cwd)))
    version = jin_version(ports.env, ports=ports)
    if version == 2:
        return _registrations(root, ports)
    if version == 1:
        return _jin_covered(root, ports=ports)
    here = code_hash(root, ports=ports)
    passed, failed, stale = [], [], 0
    for path in sorted(matches(root, ".test-record*.json", ports=ports)):
        try:
            rec = json.loads(ports.files.read_text(path))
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


def _registrations(root, ports):
    paths = ports.git.files(str(root), paths=(_zone_dir(ports=ports),))
    try:
        rows = ports.cjin.tests_for(root, paths, env=ports.env)
    except JinError as error:
        print(f"not covered: cjin tests-for cannot answer: {error}")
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


# The verdicts that leave the code not covered; unproven (no receipt for this code) only fails to count as covered.
NOT_COVERED = ("failed", "hung", "broken", "disputed", "not available")


def _jin_covered(root, *, ports):
    """`ccjin status --level unit <the lane's zone>`: exit 0, printing `covered: ...`, when at least one check is
    proven and none is failed, hung, broken, disputed or not available; else exit 1 with `not covered: ...` naming
    them (or saying none is proven). On a lane listing jin_checks, or the orc zone listing orchestrator_jin_checks,
    its unit ids select (ccjin_selector); one listing none exits 2 after the selector's line, and a nameless lane
    (nameless_lane: jin_checks but no name) exits 2 after lane_jin_checks's stderr line.
    A folder zone with no own unit checks (folder_zone_checks) has none proven: exit 1, with no ccjin call."""
    words = ccjin_selector(ports.env, root, _zone_dir(ports=ports), "unit", ports=ports)
    if words is None:
        return 2
    if not words:
        print("not covered: no unit check is proven on this exact code")
        return 1
    checks = ccjin_json(root, ["status", "--level", "unit", *words], ports=ports).get("checks", [])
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

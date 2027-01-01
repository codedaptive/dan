"""zone-tool covered: whether the code as it stands is tested."""
import json
import sys
from pathlib import Path

from dan.model.errors import JinError, ProcessError
from dan.zone.ccjin_read_refusal import ccjin_read_refusal
from dan.zone.ccjin_zone import ccjin_zone
from dan.zone.code_hash import code_hash
from dan.zone.constants import PASSING
from dan.zone.jin_team import jin_team
from dan.zone.lane_nameless import lane_nameless
from dan.zone.storage import matches


def cmd_covered(args, *, ports):
    root = Path(ports.git.root(str(ports.cwd)))
    if jin_team(ports.env, ports=ports):
        return _proven(root, ports)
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


def _proven(root, ports):
    if lane_nameless(ports=ports):
        return 2
    if refusal := ccjin_read_refusal(root, ports=ports):
        print(refusal, file=sys.stderr)
        return 2
    try:
        answer = ports.jin.proven(root, level="zut", zone=ccjin_zone(ports=ports), env=ports.env)
    except JinError as error:
        cause = error.__cause__
        print(f"ccjin could not start: {cause}" if isinstance(cause, ProcessError) else error, file=sys.stderr)
        return 2
    if answer["exit"] == 0:
        print("covered: a unit check is proven on this exact code")
        return 0
    print("not covered: no unit check is proven on this exact code")
    return 1

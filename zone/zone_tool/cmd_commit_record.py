"""zone-tool commit-record <commit> [--key K]: look up clean unit results, newest per key (on a ccjin team, the
commit's level-unit receipts)."""
import os
import subprocess

from zone_tool.ccjin_json import ccjin_json
from zone_tool.cmd_test_status import PASSING
from zone_tool.commit_record_options import commit_record_options
from zone_tool.git import git
from zone_tool.jin_team import jin_team
from zone_tool.lane_jin_checks import lane_jin_checks
from zone_tool.latest_commit_records import latest_commit_records
from zone_tool.nameless_lane import nameless_lane
from zone_tool.no_checks_line import no_checks_line
from zone_tool.top import top


def cmd_commit_record(args: list[str]) -> int:
    """zone-tool commit-record <commit> [--key K]: look up clean unit results, newest per key.

    Exit 0 clean, 1 when some key's newest record failed, 2 no record at the commit (or a commit that does not
    resolve). On a ccjin team (jin_team) the commit's own receipts answer (_jin_record); on a lane listing
    jin_checks (or the orc zone listing orchestrator_jin_checks), only its unit ids count."""
    revision, key = commit_record_options(args)
    root = top()
    try:
        commit = git("rev-parse", "--verify", f"{revision}^{{commit}}", cwd=root).strip()
    except subprocess.CalledProcessError:
        print(f"none: no clean unit-group record at {revision}")
        return 2
    if jin_team(os.environ):
        return _jin_record(root, commit, key)
    latest = latest_commit_records(root, commit, key)
    if not latest:
        print(f"none: no clean unit-group record at {commit}")
        return 2
    failures = [entry for entry in latest if entry[1]["result"] not in PASSING]
    _, rec = max(failures or latest, key=lambda entry: entry[0])
    print(f"{rec['result']} {rec['time']} commit={commit} key={rec['key'] or 'zone suite'} record={rec['record']}")
    return 1 if failures else 0


def _jin_record(root, commit: str, key: str | None) -> int:
    """`ccjin proven <commit>`'s level-unit checks: exit 1 when any failed, 0 when at least one is proven, else 2 with
    the `none:` line. ccjin selects no checks by key, so --key prints one line saying so and narrows nothing.
    On a lane listing jin_checks, or the orc zone listing orchestrator_jin_checks (lane_jin_checks), the checks whose
    id is in its unit list count instead; one listing none exits 2 with one line saying so. On a nameless lane
    (nameless_lane: jin_checks but no name) it exits 2 without calling ccjin and with no further line:
    lane_jin_checks's stderr line naming its owns is the one."""
    found = lane_jin_checks(os.environ)
    if found is None and nameless_lane(os.environ):
        return 2
    if key is not None:
        print(f"commit-record: --key {key} cannot narrow under ccjin: it is ignored")
    ids = found[1].get("unit") if found else None
    if found and not ids:
        print(no_checks_line(found[0], "unit"))
        return 2
    unit = [c for c in ccjin_json(root, ["proven", commit]).get("checks", [])
            if (c["id"] in ids if found else c.get("level") == "unit")]
    if failed := [c for c in unit if c["verdict"] == "failed"]:
        print("failed " + "; ".join(f"{c['id']} receipt={c['receipt']}" for c in failed) + f" commit={commit}")
        return 1
    if proven := [c for c in unit if c["verdict"] == "proven"]:
        print("proven " + "; ".join(f"{c['id']} receipt={c['receipt']}" for c in proven) + f" commit={commit}")
        return 0
    print(f"none: no clean unit-group record at {commit}")
    return 2

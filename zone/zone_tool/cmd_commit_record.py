"""zone-tool commit-record <commit> [--key K]: look up clean unit results, newest per key."""
import subprocess

from zone_tool.cmd_test_status import PASSING
from zone_tool.commit_record_options import commit_record_options
from zone_tool.git import git
from zone_tool.latest_commit_records import latest_commit_records
from zone_tool.top import top


def cmd_commit_record(args: list[str]) -> int:
    """zone-tool commit-record <commit> [--key K]: look up clean unit results, newest per key."""
    revision, key = commit_record_options(args)
    root = top()
    try:
        commit = git("rev-parse", "--verify", f"{revision}^{{commit}}", cwd=root).strip()
    except subprocess.CalledProcessError:
        print(f"none: no clean unit-group record at {revision}")
        return 2
    latest = latest_commit_records(root, commit, key)
    if not latest:
        print(f"none: no clean unit-group record at {commit}")
        return 2
    failures = [entry for entry in latest if entry[1]["result"] not in PASSING]
    _, rec = max(failures or latest, key=lambda entry: entry[0])
    print(f"{rec['result']} {rec['time']} commit={commit} key={rec['key'] or 'zone suite'} record={rec['record']}")
    return 1 if failures else 0

"""Read local records, or prove a clean checkout of the requested revision."""
from pathlib import Path

from dan.model.errors import GitError
from dan.zone.commit_record_options import commit_record_options
from dan.zone.constants import PASSING
from dan.zone.jin_team import jin_team
from dan.zone.lane_nameless import lane_nameless
from dan.zone.latest_commit_records import latest_commit_records
from dan.zone.proof import prove


def cmd_commit_record(args: list[str], *, ports) -> int:
    revision, key = commit_record_options(args)
    root = Path(ports.git.root(str(ports.cwd)))
    try:
        commit = ports.git.resolve(str(root), f"{revision}^{{commit}}")
    except GitError:
        print(f"none: no clean unit-group record at {revision}")
        return 2
    if jin_team(ports.env, ports=ports):
        if lane_nameless(ports=ports):
            return 2
        if key is not None:
            print(f"commit-record: --key {key} cannot narrow under ccjin: it is ignored")
        return prove(root, commit=commit, ports=ports)
    latest = latest_commit_records(root, commit, key, ports=ports)
    if not latest:
        print(f"none: no clean unit-group record at {commit}")
        return 2
    failures = [entry for entry in latest if entry[1]["result"] not in PASSING]
    _, rec = max(failures or latest, key=lambda entry: entry[0])
    print(f"{rec['result']} {rec['time']} commit={commit} key={rec['key'] or 'zone suite'} record={rec['record']}")
    return 1 if failures else 0

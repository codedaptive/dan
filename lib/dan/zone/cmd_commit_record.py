"""zone-tool commit-record <commit> [--key K]: look up clean unit results, newest per key (on a ccjin team, the
commit's level-unit receipts)."""
from pathlib import Path

from dan.model.errors import GitError
from dan.zone.ccjin_json import ccjin_json
from dan.zone.commit_record_options import commit_record_options
from dan.zone.constants import PASSING
from dan.zone.jin_team import jin_version
from dan.zone.lane_jin_checks import lane_jin_checks
from dan.zone.latest_commit_records import latest_commit_records
from dan.zone.nameless_lane import nameless_lane
from dan.zone.no_checks_line import no_checks_line
from dan.zone.proof import proven


def cmd_commit_record(args: list[str], *, ports) -> int:
    """zone-tool commit-record <commit> [--key K]: look up clean unit results, newest per key.

    Exit 0 clean, 1 when some key's newest record failed, 2 no record at the commit (or a commit that does not
    resolve). Jin 2 reads proven at the resolved commit. Jin 1 reads receipts (_jin_record). On a lane listing
    jin_checks (or the orc zone listing orchestrator_jin_checks), only its unit ids count."""
    revision, key = commit_record_options(args)
    root = Path(ports.git.root(str(ports.cwd)))
    try:
        commit = ports.git.resolve(str(root), f"{revision}^{{commit}}")
    except GitError:
        print(f"none: no clean unit-group record at {revision}")
        return 2
    version = jin_version(ports.env, ports=ports)
    if version == 2:
        if key is not None:
            print(f"commit-record: --key {key} cannot narrow under cjin: it is ignored")
        return proven(root, commit, status=False, ports=ports)
    if version == 1:
        return _jin_record(root, commit, key, ports=ports)
    latest = latest_commit_records(root, commit, key, ports=ports)
    if not latest:
        print(f"none: no clean unit-group record at {commit}")
        return 2
    failures = [entry for entry in latest if entry[1]["result"] not in PASSING]
    _, rec = max(failures or latest, key=lambda entry: entry[0])
    print(f"{rec['result']} {rec['time']} commit={commit} key={rec['key'] or 'zone suite'} record={rec['record']}")
    return 1 if failures else 0


def _jin_record(root, commit: str, key: str | None, *, ports) -> int:
    """Read unit checks from `ccjin status` at a clean HEAD, otherwise from `ccjin proven <commit>`.
    A failure exits 1. Next, caller environment differences at a clean HEAD exit 2 and name the variables.
    Otherwise any proven check exits 0, or no proof exits 2 with the `none:` line.
    ccjin selects no checks by key, so --key prints one line saying so and narrows nothing.
    On a lane listing jin_checks, or the orc zone listing orchestrator_jin_checks (lane_jin_checks), the checks whose
    id is in its unit list count instead; one listing none exits 2 with one line saying so. On a nameless lane
    (nameless_lane: jin_checks but no name) it exits 2 without calling ccjin and with no further line:
    lane_jin_checks's stderr line naming its owns is the one."""
    found = lane_jin_checks(ports.env, ports=ports)
    if found is None and nameless_lane(ports.env, ports=ports):
        return 2
    if key is not None:
        print(f"commit-record: --key {key} cannot narrow under ccjin: it is ignored")
    ids = found[1].get("unit") if found else None
    if found and not ids:
        print(no_checks_line(found[0], "unit"))
        return 2
    clean_head = (commit == ports.git.resolve(str(root))
                  and not ports.git.status(str(root), untracked="normal"))
    return _unit_verdict(commit, _unit_checks(root, commit, ids, clean_head, ports=ports), clean_head)


def _unit_checks(root, commit: str, ids: list[str] | None, clean_head: bool, *, ports) -> list[dict]:
    if clean_head:
        answer = ccjin_json(root, ["status", *ids] if ids else ["status", "--level", "unit"], ports=ports)
        if answer.get("exit") not in (0, 1, 6):
            return []
    else:
        answer = ccjin_json(root, ["proven", commit], ports=ports)
    return [c for c in answer.get("checks", []) if (c["id"] in ids if ids else c.get("level") == "unit")]


def _unit_verdict(commit: str, unit: list[dict], clean_head: bool) -> int:
    if failed := [c for c in unit if c["verdict"] == "failed"]:
        print("failed " + "; ".join(f"{c['id']} receipt={c['receipt']}" for c in failed) + f" commit={commit}")
        return 1
    if clean_head and (changed := [c for c in unit if c.get("caller_env")]):
        print("unproven " + "; ".join(f"{c['id']} caller_env differs: {', '.join(c['caller_env'])}"
                                      for c in changed) + f" commit={commit}")
        return 2
    if proven := [c for c in unit if c["verdict"] == "proven"]:
        print("proven " + "; ".join(f"{c['id']} receipt={c['receipt']}" for c in proven) + f" commit={commit}")
        return 0
    print(f"none: no clean unit-group record at {commit}")
    return 2

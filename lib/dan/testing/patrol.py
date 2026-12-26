"""An independent machine for each patrol test."""
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.patrol import FakeLedger
from dan.fakes.proc import FakeProc
from dan.model.process import Result
from dan.ports.patrol import PatrolPorts
from dan.testing.patrol_records import work_tree


def patrol_inputs(*folders, now=1_800_000_000):
    clock = FakeClock(now)
    files = FakeFiles(*folders, clock=clock)
    return patrol_ports(files, clock)


def patrol_ports(files, clock):
    """Share the same storage and observation time with a team's existing ports. Its ps lists no processes."""
    git = FakeGit(clock)
    proc = FakeProc(clock)
    proc.programs["ps"] = lambda call: (0, Result(0))
    return PatrolPorts(files, clock, git, git, proc, FakeLedger(files))


def wait_evidence(records, texts, rows, now, activity, commits=None):
    import json
    from pathlib import Path
    from types import SimpleNamespace

    root = Path("/team")
    ports = patrol_inputs(root / "land/wo", root / "land/reviews", now=now)
    for lane, text in texts.items():
        directory = root / "workcrews" / lane
        ports.files.ensure_folder(directory)
        ports.files.write_text(directory / ".ledger.md", text)
    for i, row in enumerate(rows):
        ports.files.write_text(root / "land/reviews" / f"{i}.json", json.dumps(row))
    for record in records:
        tree = Path(record["tree"])
        ports.files.ensure_folder(tree)
        ports.ledger.activity[tree] = activity[tree] if isinstance(activity, dict) else activity
        when = commits[tree] if commits is not None else now - 12 * 3600
        if when is not None:
            work_tree(ports, tree, when)
    return ports, SimpleNamespace(root=root, m={"land": {"enabled": True, "v55": True}})

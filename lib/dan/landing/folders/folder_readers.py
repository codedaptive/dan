from pathlib import Path

from dan.landing.folders.names_request import names_request
from dan.landing.land_files import SETS_FILE
from dan.landing.shared.records import open_records, read_record
from dan.model.errors import ProcessError
from dan.model.files import record_text
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def folder_readers(ports: LandingPorts, team: Team, rec: dict, tree: Path) -> list[str]:
    """Each process, landing set and other live request that still uses tree, named for a refusal. A process is
    named once, by the first use lsof lists; an lsof that cannot run is named as a reader."""
    root = ports.files.resolve(tree)
    try:
        readers = _processes(ports, root)
    except (ProcessError, OSError) as error:
        readers = [f"unknown processes: lsof could not be read: {error}"]
    sets = read_record(ports.files, team.dir / SETS_FILE, {})
    readers += [f"set {name}" for name, row in sets.items() if names_request(row["members"], rec["zone"], rec["wo"])]
    readers += [f"request {other['wo']}" for path, other in open_records(ports, team)
                if path != team.wo_file(rec["wo"]) and other.get("tree")
                and ports.files.resolve(Path(other["tree"])) == root]
    return readers


def _processes(ports: LandingPorts, root: Path) -> list[str]:
    listed = ports.proc.run(["lsof", "-F", "pfn"], stdin=None, timeout=120)
    found, pid, descriptor = {}, None, ""
    for line in record_text(listed.stdout, "replace").splitlines():
        kind, value = line[:1], line[1:]
        if kind == "p":
            pid = int(value)
        elif kind == "f":
            descriptor = value
        elif kind == "n" and pid != ports.pid and Path(value).is_relative_to(root):
            found.setdefault(pid, "cwd" if descriptor == "cwd" else f"open file {value}")
    if listed.returncode and not listed.stdout:
        raise OSError(f"lsof exited {listed.returncode}")
    return [f"pid {pid} ({use})" for pid, use in found.items()]

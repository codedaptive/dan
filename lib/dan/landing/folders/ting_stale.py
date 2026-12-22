import json

from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts


def ting_stale(ports: LandingPorts, rec: dict, wo: str) -> None:
    try:
        if not ports.which(ports.ting):
            return
        checkpoint = ports.proc.run([ports.ting, "checkpoint", "--json", rec["tree"]])
        status = json.loads(checkpoint.stdout)
        affected = ports.proc.run([ports.ting, "affected", "--json", "-p", rec["tree"], *rec["paths"]])
        stale = _paths(json.loads(affected.stdout).get("staleFiles", []))
        fresh = status["fresh"]
        if not isinstance(fresh, bool):
            return
        if not fresh and type(status["pending"]) is not int:
            return
    except (ProcessError, OSError, ValueError, KeyError, TypeError, AttributeError):
        return
    if not fresh:
        ports.output(f"{wo}: Ting's index is not fresh: {status['pending']} files pending")
    if stale:
        ports.output(f"{wo}: stale in Ting's index: {', '.join(stale)} (only what Ting reports)")


def _paths(entries: list) -> list[str]:
    if not isinstance(entries, list):
        raise ValueError("expected a list of stale files")
    paths = [entry["path"] if isinstance(entry, dict) else entry for entry in entries]
    if not all(isinstance(path, str) and path for path in paths):
        raise ValueError("expected stale file paths")
    return paths

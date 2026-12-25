from pathlib import Path

from dan.landing.folders.wuji_status import wuji_status
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts


def partner_merge_base(ports: LandingPorts, top: Path, zone: str, rec: dict) -> str | None:
    command = ["git", "rev-list", "--merges", "HEAD", "--not", f"zone/{zone}"]
    try:
        git = ports.run_tool(command, cwd=top)
    except OSError as error:
        raise RuntimeError(f"{' '.join(command)}: {error}") from error
    if git.returncode:
        raise RuntimeError(f"{' '.join(command)} exited {git.returncode}: {git.stderr.strip()}")
    merges = git.stdout.split()
    if not merges:
        return None
    try:
        wuji_status(ports, top)
    except JjError as error:
        raise RuntimeError(
            f"ccwuji status in {top}: {error}; its history holds partner merge {merges[0]}, "
            "so the zone merge-base would charge partner code"
        ) from error
    for base in (rec.get("base"), rec.get("zone_boundary")):
        if isinstance(base, str) and base and any(merge.startswith(base) for merge in merges):
            return base
    raise RuntimeError(
        f"{top}: no recorded partner base among the merges headed by {merges[0]} "
        f"(base={rec.get('base')!r}, zone_boundary={rec.get('zone_boundary')!r})"
    )

from __future__ import annotations

import shlex

from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .tier import clone_shell_path, ssh, tier_host

# Above aimodel's 35 GiB replay stop, with room for one validation build's growth.
DISK_FLOOR_GIB = 60


def remote_free_gib(ports: LandingPorts, a: dict) -> float | None:
    """Free GiB on the validation machine's volume holding a["path"], or None when it cannot be read.

    The measure is the remote macOS volume's, and dan.buildq.capacity is the one place that knows how to read it
    (NSURL important-usage capacity), so its source is shipped over ssh stdin and run there. A wsl tier has no such
    measure: disk_check skips it before calling here."""
    try:
        # Homebrew's python first, as remote_check's PATH: the product's python, not the Apple 3.9 on ssh's PATH.
        r = ssh(ports, a, f'PATH="/opt/homebrew/bin:/usr/local/bin:$PATH" python3 - {clone_shell_path(a["path"])}', timeout=60,
                input=ports.files.read_text(ports.root / "lib/dan/buildq/capacity.py") + ports.capacity_driver)
    except (OSError, ProcessError):
        return None
    if r.returncode:
        return None
    try:  # the driver's print is the last stdout line; the parse takes that line
        return float(r.stdout.split()[-1])
    except (IndexError, ValueError):
        return None


def floor_clean_command(path: str, keep: list[str]) -> str:
    # A negated ignore rule makes a kept folder not-ignored, so -X leaves it. An exclude pathspec (":!path") does not:
    # git clean -d removes an ignored folder whole (moot, #3880, 2026-11-11: the neural-embed weights went).
    keeps = " ".join(f"-e {shlex.quote('!/' + entry.strip('/'))}" for entry in [".codegraph", *keep])
    return f"cd {clone_shell_path(path)} && git clean -q -f -d -X {keeps} -- ."


def disk_check(ports: LandingPorts, team: Team, a: dict) -> dict:
    if tier_host(ports, a) is not None:  # remote_free_gib's measure is the macOS volume's; a shell tier has none
        return {"skipped": "wsl tier: no free-space measure"}
    free = remote_free_gib(ports, a)
    if free is None:
        return {"error": "free space unreadable"}
    floor = a.get("disk_floor_gib", DISK_FLOOR_GIB)
    disk = {"free_gib": free, "floor_gib": floor, "cleaned": False}
    if free >= floor:
        return disk
    clean = ssh(ports, a, floor_clean_command(a["path"], a.get("keep", [])))
    if clean.returncode:
        return disk | {"error": clean.stderr.strip() or "disk-floor clean failed"}
    disk["cleaned"] = True
    after = remote_free_gib(ports, a)
    if after is None:
        return disk | {"error": "free space unreadable after cleaning"}
    return disk | {"free_after_gib": after}

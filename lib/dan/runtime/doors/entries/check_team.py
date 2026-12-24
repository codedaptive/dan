"""codeteam-check-team <team | manifest.toml> [...]: check a team's setup against docs/new-team.md, read-only.

Prints one line per check, PASS / FIX / INFO, and exits 1 if anything needs fixing. It ends with a machine-wide
INFO / PASS version report on each tool a team manifest names under `tools`. It changes nothing and never writes into a
product repo. Written 2026-11-05 after tessera's setup missed the build settings, a clean target, the whole-zone test
rows and more; run it before unhalting a new team, and after any change to the harness.
"""
import os
from functools import partial
from pathlib import Path

from dan.ports.session import CheckPorts
from dan.program.session import open_session, runtime_ports
from dan.runtime.check_team import setup, versions
from dan.runtime.check_team.devlop_root import devlop_root
from dan.runtime.check_team.seat_cwds import seat_cwds
from dan.runtime.packages import Packages


def check_team(root: Path, argv: list[str]) -> int:
    home = Path.home()
    catalog = home / "dev_docs/simple-machines-docs/shared/agent_catalog/v4"
    bad = 0

    def failed():
        nonlocal bad
        bad += 1

    runtime = runtime_ports(checkout=root)
    ports = CheckPorts(stdout=runtime.stdout, root=root, catalog=catalog, home=home, env=os.environ, uid=os.getuid(),
                       files=runtime.files, proc=runtime.proc, find_tool=runtime.find_tool, failure=failed,
                       package_checks=Packages(runtime).package_checks, record_ignore_checks=Packages.record_ignore_checks)
    seats = partial(seat_cwds, open_session(runtime, None))
    for team in argv or [p.stem for p in sorted((root / "teams").glob("*.toml"))]:
        try:
            setup.check(ports, team, seats=seats)
        except Exception as e:
            setup.say(ports, False, f"check failed: {type(e).__name__}: {e}")
    try:
        for row in devlop_root(ports.files, ports.home):
            setup.say(ports, *row)
    except Exception as e:
        setup.say(ports, False, f"~/devlop root check failed: {type(e).__name__}: {e}")
    try:
        versions.tool_versions(ports)
    except Exception as e:
        setup.say(ports, None, f"tool versions not checked: {type(e).__name__}: {e}")
    return 1 if bad else 0

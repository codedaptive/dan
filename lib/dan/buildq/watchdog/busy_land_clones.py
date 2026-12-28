import json
from functools import partial

from dan.buildq.ps_command import ps_command
from dan.buildq.slot.ps_guard import PsGuard
from dan.buildq.watchdog.constants import LAND_STAGES


def busy_land_clones(ports, stages, command=None):
    """{(manifest, "itest" | "validate")} for each live Stage 5 or 6 run, read from the landing tool's stage records
    (run/restart/stages; codeteam-land stage_admit). A record holds its runner's pid, and the runner's command line
    names its team's manifest. When that command cannot be read, the record holds that clone of every team ("*")."""
    command = command or partial(ps_command, PsGuard.for_watchdog(ports), missing=None)
    busy = set()
    for f in ports.files.glob(stages, "*.json"):
        try:
            row = json.loads(ports.files.read_text(f))
            kind, pid = LAND_STAGES.get(row.get("stage")), int(row["pid"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if kind is None or not ports.proc.pid_alive(pid):
            continue
        said = command(pid)
        if said is None:
            busy.add(("*", kind))
            continue
        busy |= {(str(ports.files.resolve(ports.expand(word))), kind) for word in said.split() if word.endswith(".toml")}
    return busy

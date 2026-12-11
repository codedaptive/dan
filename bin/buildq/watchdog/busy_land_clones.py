import json
import os
from pathlib import Path

from codeteam_pid_alive import pid_alive
from buildq.watchdog.command_of import command_of
from buildq.watchdog.constants import LAND_STAGES


def busy_land_clones(stages, command=None):
    """{(manifest, "itest" | "validate")} for each live Stage 5 or 6 run, read from the landing tool's stage records
    (run/restart/stages; codeteam-land stage_admit). A record holds its runner's pid, and the runner's command line
    names its team's manifest. When that command cannot be read, the record holds that clone of every team ("*")."""
    command = command or command_of
    busy = set()
    for f in Path(stages).glob("*.json"):
        try:
            row = json.loads(f.read_text())
            kind, pid = LAND_STAGES.get(row.get("stage")), int(row["pid"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if kind is None or not pid_alive(pid):
            continue
        said = command(pid)
        if said is None:
            busy.add(("*", kind))
            continue
        busy |= {(os.path.realpath(os.path.expanduser(word)), kind) for word in said.split() if word.endswith(".toml")}
    return busy

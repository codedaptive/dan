"""The team's allow list: paths outside a lane's walls that the orchestrator lets the lane write or run in.

The file is <team root>/team/guard-allow.toml. It is Orc's to edit (team/ is outside every lane's walls); the guard
only reads it, anew on every call, so a change takes effect on the lane's next call. Each top-level table is keyed by
a lane name, or "*" for every lane of the team; each holds `write` (edits and shell writes) and `run` (make, test,
build and package-manager project roots), lists of absolute or `~` paths. A listed folder covers what is under it:

    ["*"]
    run = ["~/devlop/shared-fixtures"]

    [hooks]
    write = ["/opt/scratch/hooks-out"]
    run = ["~/devlop/vendor/tool"]

A missing file lists nothing. A file that cannot be read or parsed, or whose lane or "*" table is not a table, or
whose list is not a list of strings, is logged as an error and grants nothing: a broken list never widens the walls.
"""
import os
import tomllib

from zone_guard.config import LANE, TEAM_ROOT
from zone_guard.log import log
from zone_guard.resolve import resolve


def _listed(kind):
    """The paths of kind listed for this lane and for "*"; empty when the file is missing or broken."""
    file = TEAM_ROOT / "team" / "guard-allow.toml"
    try:
        data = tomllib.loads(file.read_text())
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as e:   # ValueError covers tomllib.TOMLDecodeError and a non-UTF-8 file
        log("error", f"guard-allow: {file}: {e}")
        return []
    listed = []
    for name in (LANE, "*"):
        table = data.get(name, {})
        if not isinstance(table, dict):
            log("error", f"guard-allow: {file}: [{name}] is not a table")
            return []
        paths = table.get(kind, [])
        if not isinstance(paths, list) or not all(isinstance(x, str) for x in paths):
            log("error", f"guard-allow: {file}: [{name}] {kind} is not a list of strings")
            return []
        listed += paths
    return listed


def guard_allowed(p, kind):
    """Whether the allow list lets this lane at the resolved path p for kind ("write" or "run"). A session with no
    lane worktree has no team root and so no list. A listed entry that is not absolute after ~ is expanded grants
    nothing; the rest are resolved as the guard resolves every path (realpath)."""
    if TEAM_ROOT is None:
        return False
    for entry in _listed(kind):
        entry = os.path.expanduser(entry)
        if not os.path.isabs(entry):
            continue
        entry = resolve(entry, "/")
        if p == entry or p.startswith(entry + "/"):
            log("allow", f"guard-allow lane={LANE} path={p} kind={kind}")
            return True
    return False

"""codeteam v1 loaded as a library. `v1` is made here, once, at import: every module that uses v1 imports this one
object, so a patch of an attribute on it reaches every caller."""
import importlib.machinery
import importlib.util
import os
import sys
from functools import partial
from pathlib import Path

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.team import LegacySeats
from dan.model.team import TeamSettings
from dan.ports.team import TeamPorts
from dan.team.append_channel_line import append_channel_line as append_line
from dan.team.constants import CODETEAM2, CT_HOME
from dan.team.team import Team


def load_v1():
    p = CT_HOME / "bin" / "codeteam"
    loader = importlib.machinery.SourceFileLoader("codeteam_v1", str(p))
    spec = importlib.util.spec_from_loader("codeteam_v1", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


v1 = load_v1()


files = LocalFiles()
clock = SystemClock()
append_channel_line = partial(append_line, files, clock)


def _install_record():
    # Read the installer once for this team.
    spec = importlib.util.spec_from_file_location("codeteam_install_record",
                                                  CT_HOME / "share" / "codeteam_install_record.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.install_record()


class LoopManifest(v1.Team):
    """Render only the verbs owned by the loop with the v2 executable."""
    def cmd(self, verb):
        if verb in {"say", "watch", "await", "launch", "sleep", "status", "nudge", "compact-now"}:
            return f"{CODETEAM2} {verb} {self.manifest}"
        return super().cmd(verb)


def _warn(message):
    print(message, file=sys.stderr)


def open_team(manifest):
    path = str(Path(manifest).expanduser().resolve())
    legacy = LoopManifest(path)
    ports = TeamPorts(files, clock, LegacySeats(v1, legacy), Path.home() / ".claude/tasks", _warn)
    try:
        record = _install_record()
    except Exception as error:
        # Report a broken installer only when a session requests trust.
        record = error.with_traceback(None)
    config = Path(os.environ.get("CODETEAM_CLAUDE_JSON", Path.home() / ".claude.json")).expanduser()
    team = Team(path, TeamSettings(os.environ.get("CT_LANE_CAP", "16"), config, record), ports)
    # W3b–d callers still pass this object to v1 patrol, scheduler and CLI operations.
    team.t = legacy
    return team

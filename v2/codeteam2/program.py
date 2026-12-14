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
from dan.adapters.git import GitAdapter
from dan.adapters.patrol import SessionLedger
from dan.adapters.proc import ProcAdapter
from dan.adapters.team import LegacySeats
from dan.model.team import TeamSettings
from dan.patrol.findings import findings as round_findings
from dan.patrol.latest import latest as read_round
from dan.patrol.record import record as save_round
from dan.patrol.review_waits import review_waits as read_reviews
from dan.ports.patrol import PatrolPorts
from dan.ports.team import AgentCheck, TeamPorts
from dan.team import check_agents as agents
from dan.team.append_channel_line import append_channel_line as append_line
from dan.team.constants import CODETEAM2, CT_HOME
from dan.team.first_prompt import first_prompt as read_prompt
from dan.team.helper_meta import helper_meta as read_meta
from dan.team.helper_state import helper_state as read_helper
from dan.team.own_work_tree import own_work_tree as is_work_tree
from dan.team.sender_refusal import sender_refusal as refusal
from dan.team.team import Team
from dan.team.up_start import up_start as start_session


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
    # The session ledger, scheduler and CLI still need the session library’s team.
    team.t = legacy
    return team


def check_agents(rt, sessions, status, st, now, held):
    """The machine-wide turn can be redirected between ticks."""
    override = os.environ.get("CODETEAM_RESUME_TURN")
    turn = Path(override) if override else Path.home() / ".local/state/codeteam2/resume-turn.json"
    actions = AgentCheck(rt.team, rt.store, rt.herdr, rt.transcript, rt.stop, rt.log, rt._waits)
    agents.check_agents(files, turn, actions, sessions, status, st, now, held)


proc = ProcAdapter()
git = GitAdapter(proc, files, env=os.environ)
session_git = GitAdapter(proc, files, env=os.environ, session=True)
patrol_ports = PatrolPorts(files, clock, git, session_git, proc, SessionLedger(v1))
findings = partial(round_findings, patrol_ports)
record = partial(save_round, files, clock)
latest = partial(read_round, files)
review_waits = partial(read_reviews, files)
helper_meta = partial(read_meta, files)
helper_state = partial(read_helper, files)
_first_prompt = partial(read_prompt, files)
own_work_tree = partial(is_work_tree, git, files)
sender_refusal = partial(refusal, files, lambda manifest: open_team(manifest))
up_start = partial(start_session, clock)

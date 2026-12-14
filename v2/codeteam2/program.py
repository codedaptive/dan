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
from dan.adapters.proc import ProcAdapter
from dan.adapters.team import LegacySeats
from dan.model.scheduler import Mirror
from dan.model.team import TeamSettings
from dan.patrol.latest import latest as read_round
from dan.ports.team import TeamPorts
from dan.team.append_channel_line import append_channel_line as append_line
from dan.team.constants import CODETEAM2, CT_HOME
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
    # Only the legacy session ledger and CLI consume the v1 object.
    team.t = legacy
    team.mirror = Mirror(legacy.repo, legacy.m, legacy.prefix, legacy.exchange, legacy.integration,
                         legacy.base, legacy.lab)
    return team


def machine_path(variable, name):
    override = os.environ.get(variable)
    return Path(override) if override else Path.home() / ".local/state/codeteam2" / name


model_turns_path = partial(machine_path, "CODETEAM_MODEL_TURNS", "model-turns.json")
resume_turn_path = partial(machine_path, "CODETEAM_RESUME_TURN", "resume-turn.json")


proc = ProcAdapter()
git = GitAdapter(proc, files, env=os.environ)
session_git = GitAdapter(proc, files, env=os.environ, session=True)
latest = partial(read_round, files)
own_work_tree = partial(is_work_tree, git, files)
sender_refusal = partial(refusal, files, lambda manifest: open_team(manifest))
up_start = partial(start_session, clock)


def open_panes(session):
    """Use the same foreground process reader for the loop and the continue sweep."""
    from dan.adapters.launchd import Launchctl
    from dan.adapters.panes import TerminalPanes

    from codeteam2.herdr.constants import HERDR_BIN

    return TerminalPanes(proc, files, clock, session, herdr=HERDR_BIN, tmux="tmux",
                         socket="codeteam", env=os.environ, use_terminal=False,
                         directory=Path.home() / ".local/state/codeteam2/launchd",
                         launchd=Launchctl(proc, files, clock))


def open_runtime(team, log=print, herdr=None, store=None, transport=None):
    """Compose the loop once per team. Sample redirected turn paths and child environments at use."""
    from codeteam_disk_free import disk_free_gib
    from dan.adapters.mailstore import SqliteMailStore
    from dan.adapters.net import HttpNet
    from dan.adapters.patrol import SessionLedger
    from dan.ports.scheduler import SchedulerPorts
    from dan.program.mirror import PUSH_THEN_SWEEP
    from dan.scheduler.runtime import Runtime

    from codeteam2 import screen
    from codeteam2.docs_loader import load_docs_queue
    from codeteam2.screen.own_paste import own_paste
    from codeteam2.screen.permission_prompt import QUESTION
    from codeteam2.transport import PromptTransport

    panes = herdr or open_panes(team.herdr_session)
    mail = store or SqliteMailStore(team.dir / "messages.db", team.dir / "messages.log", files=files, clock=clock)
    ports = SchedulerPorts(
        files=files, clock=clock, git=git, session_git=session_git, proc=proc, ledger=SessionLedger(v1),
        panes=panes, store=mail, transport=transport or PromptTransport(panes),
        screen=screen, own_paste=own_paste, question=QUESTION, docs_queue=load_docs_queue,
        disk_free_gib=partial(disk_free_gib, proc=proc), net=HttpNet(),
        open_team=open_team, model_turns=model_turns_path, resume_turn=resume_turn_path,
        context=os.getenv, child_env=os.environ.copy, mirror_script=PUSH_THEN_SWEEP)
    return Runtime(team, ports, log)

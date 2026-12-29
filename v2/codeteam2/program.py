"""Build the loop's session and history on demand, shared within this process."""
import os
import shutil
import sys
from functools import cache, partial
from pathlib import Path

from dan.adapters.git import GitAdapter
from dan.adapters.team import LegacySeats
from dan.model.scheduler import Mirror
from dan.model.team import TeamSettings
from dan.ports.team import TeamPorts
from dan.program.session import open_session, runtime_ports
from dan.program.team_memory import team_memory
from dan.team.constants import CODETEAM2, CT_HOME
from dan.team.team import Team
from dan.manifest.install_record import install_record

from .central_team_memory import central_team_memory
from .lazy_team_memory import LazyTeamMemory
from .machine import machine, open_panes
from .team_terminals import team_terminals


@cache
def loop_session():
    return open_session(runtime_ports(checkout=CT_HOME), None)


def loop_manifest(session):
    class LoopManifest(session.Team):
        """Render only the verbs owned by the loop with the v2 executable."""
        def cmd(self, verb):
            if verb in {"say", "watch", "await", "launch", "sleep", "status", "nudge", "compact-now",
                        "handoff", "decide", "decisions", "milestone-status"}:
                return f"{CODETEAM2} {verb} {self.manifest}"
            return super().cmd(verb)

    return LoopManifest


def _warn(message):
    print(message, file=sys.stderr)


def open_team(manifest, *, session=None):
    session = session or loop_session()
    files, clock = machine.files, machine.clock
    path = str(Path(manifest).expanduser().resolve())
    legacy = loop_manifest(session)(path)
    try:
        record = install_record(files=files, team=legacy.product)
    except Exception as error:
        record = error.with_traceback(None)
    known = {} if isinstance(record, Exception) else record
    seats = LegacySeats(session, legacy, install_record=known, hooks_sha256=known.get("hooks_sha256"))
    ports = TeamPorts(files, clock, seats, Path.home() / ".claude/tasks", _warn, os.environ)
    config = Path(os.environ.get("CODETEAM_CLAUDE_JSON", Path.home() / ".claude.json")).expanduser()
    team = Team(path, TeamSettings(os.environ.get("CT_LANE_CAP", "16"), config, record), ports)
    team.mirror = Mirror(legacy.repo, legacy.m, legacy.prefix, legacy.exchange, legacy.integration,
                         legacy.base, legacy.lab)
    team.memory = LazyTeamMemory(partial(team_memory, team.data.manifest, team.manifest, team.home,
                                         Path.home()))
    team.central_memory = central_team_memory(team)
    return team


def machine_path(variable, name):
    override = os.environ.get(variable)
    return Path(override) if override else Path.home() / ".local/state/codeteam2" / name


model_turns_path = partial(machine_path, "CODETEAM_MODEL_TURNS", "model-turns.json")
resume_turn_path = partial(machine_path, "CODETEAM_RESUME_TURN", "resume-turn.json")


def open_runtime(team, log=print, herdr=None, store=None, transport=None, terminals=None,
                 hc_core=None, herdr_app=None):
    """Compose the loop once per team. Sample redirected turn paths and child environments at use."""
    from dan.buildq.capacity import disk_free_gib
    from dan.adapters.hc_core import HcServer
    from dan.adapters.herdr_app import HerdrAppCommand
    from dan.adapters.mailstore import SqliteMailStore
    from dan.adapters.net import HttpNet
    from dan.adapters.patrol import SessionLedger
    from dan.ports.scheduler import SchedulerPorts
    from dan.program.mirror import SWEEP_BRANCHES
    from dan.scheduler.runtime import Runtime
    from dan.scheduler.team_seat_record import TeamSeatRecord
    from dan.screen import codex_screen
    from dan.screen import reader as screen
    from dan.screen.permission_prompt import QUESTION

    from dan.landing.documents.jobs import DocumentationJobs
    from dan.seat.terminals_transport import TerminalsTransport

    files, clock, proc = machine.files, machine.clock, machine.proc
    session_git = GitAdapter(proc, files, env=os.environ, session=True)
    panes = herdr or open_panes(team.herdr_session)
    mail = store or SqliteMailStore(team.dir / "messages.db", team.dir / "messages.log", files=files, clock=clock)
    if terminals is None:
        terminals = team_terminals(team.product, os.environ)
    if hc_core is None:
        seat_env = {name: team.expand(value) for name, value in team.data.manifest.get("env", {}).items()}
        hc_core = HcServer(shutil.which("hc") or str(Path.home() / ".local/bin/hc"), os.environ, seat_env)
    if herdr_app is None:
        herdr_app = HerdrAppCommand(proc)
    ports = SchedulerPorts(
        files=files, clock=clock, git=machine.git, session_git=session_git, proc=proc, ledger=SessionLedger(loop_session()),
        panes=panes, open_terminals=lambda _env: terminals, store=mail,
        transport=transport or TerminalsTransport(terminals, TeamSeatRecord(team)),
        screen=screen, question=QUESTION, docs_queue=lambda: DocumentationJobs(files, clock),
        disk_free_gib=partial(disk_free_gib, proc=proc), net=HttpNet(),
        open_team=open_team, model_turns=model_turns_path, resume_turn=resume_turn_path,
        context=os.getenv, child_env=os.environ.copy, sweep_script=SWEEP_BRANCHES, herdr_app=herdr_app)
    return Runtime(team, ports, log, hc_core=hc_core, codex_screen=codex_screen)

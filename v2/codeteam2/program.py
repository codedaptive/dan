import os
import sys
from functools import cache, partial
from pathlib import Path

from dan.adapters.git import GitAdapter
from dan.adapters.team import LegacySeats
from dan.manifest.read_codex_policy import read_codex_policy
from dan.model.scheduler import Mirror
from dan.model.team import TeamSettings
from dan.paths.env_name import env_name
from dan.ports.team import TeamPorts
from dan.program.session import open_session, runtime_ports
from dan.runtime.backup_remote import backup_remote
from dan.runtime.codex_launch_argv import codex_launch_argv
from dan.runtime.codex_profile_write import codex_profile_write
from dan.runtime.native_launch_argv import native_launch_argv
from dan.runtime.native_pilot_binary import native_pilot_binary
from dan.team.constants import CODETEAM2, CT_HOME
from dan.team.team import Team
from dan.team.install import install_record
from dan.wujiflow.save_push_answer import save_push_answer

from .machine import machine, open_panes


@cache
def loop_session():
    return open_session(runtime_ports(checkout=CT_HOME), None)


def loop_manifest(session):
    class LoopManifest(session.Team):
        """Render only the verbs owned by the loop with the v2 executable."""
        def cmd(self, verb):
            if verb in {"say", "watch", "await", "launch", "sleep", "status", "nudge", "compact-now"}:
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
    ports = TeamPorts(files, clock, LegacySeats(session, legacy), Path.home() / ".claude/tasks", _warn)
    try:
        record = install_record(legacy.m.get("v2", {}).get("install_record"), files=files)
    except Exception as error:
        record = error.with_traceback(None)
    config = Path(os.environ.get(env_name("CODETEAM_CLAUDE_JSON"), Path.home() / ".claude.json")).expanduser()
    team = Team(path, TeamSettings(os.environ.get("CT_LANE_CAP", "16"), config, record), ports,
                save_push_answer=save_push_answer(machine.git, str(legacy.repo), legacy.m))
    team.mirror = Mirror(legacy.repo, legacy.m, legacy.prefix, legacy.exchange, legacy.integration,
                         legacy.base, legacy.lab)
    team.backup_remote = partial(backup_remote, session.ports, legacy)
    team.read_codex_policy = partial(read_codex_policy, files, Path.home())
    team.codex_profile_write = partial(codex_profile_write, files)
    team.codex_launch_argv = codex_launch_argv
    team.native_launch_argv = native_launch_argv
    team.native_pilot_binary = partial(native_pilot_binary, files=files, proc=machine.proc,
                                       read_record=install_record)
    return team


def machine_path(variable, name):
    override = os.environ.get(variable)
    return Path(override) if override else Path.home() / ".local/state/codeteam2" / name


model_turns_path = partial(machine_path, env_name("CODETEAM_MODEL_TURNS"), "model-turns.json")
resume_turn_path = partial(machine_path, env_name("CODETEAM_RESUME_TURN"), "resume-turn.json")


def open_runtime(team, log=print, herdr=None, store=None, transport=None):
    """Compose the loop once per team. Sample redirected turn paths and child environments at use."""
    from dan.buildq.capacity import disk_free_gib
    from dan.manifest.seat_harness import seat_harness
    from dan.adapters.mailstore import SqliteMailStore
    from dan.adapters.net import HttpNet
    from dan.adapters.patrol import SessionLedger
    from dan.ports.scheduler import SchedulerPorts
    from dan.program.mirror import MIRROR_PROGRAM
    from dan.scheduler.runtime import Runtime
    from dan.screen import reader as screen
    from dan.screen.codex_screen import CodexScreen
    from dan.screen.own_paste import own_paste
    from dan.screen.permission_prompt import QUESTION

    from dan.landing.documents.jobs import DocumentationJobs
    from codeteam2.transport import PromptTransport

    files, clock, proc = machine.files, machine.clock, machine.proc
    session_git = GitAdapter(proc, files, env=os.environ, session=True)
    panes = herdr or open_panes(team.herdr_session)
    mail = store or SqliteMailStore(team.dir / "messages.db", team.dir / "messages.log", files=files, clock=clock)
    ports = SchedulerPorts(
        files=files, clock=clock, git=machine.git, session_git=session_git, proc=proc, ledger=SessionLedger(loop_session()),
        panes=panes, store=mail, transport=transport or PromptTransport(panes),
        screen=screen, own_paste=own_paste, question=QUESTION, docs_queue=lambda: DocumentationJobs(files, clock),
        disk_free_gib=partial(disk_free_gib, proc=proc), net=HttpNet(),
        open_team=open_team, model_turns=model_turns_path, resume_turn=resume_turn_path,
        context=os.getenv, child_env=os.environ.copy, mirror_script=MIRROR_PROGRAM)
    return Runtime(team, ports, CodexScreen(screen), seat_harness, log)

"""Composition for codeteam's session and the standalone session tools."""

import os
import platform
import shutil
import subprocess
import sys
import tarfile
from functools import cache, cached_property, partial
from operator import attrgetter
from pathlib import Path
from types import SimpleNamespace

from dan.adapters.backup import mark
from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.hooks.zone_guard.code_package_folder import (
    PACKAGE_MARKERS,
    code_package_folder,
)
from dan.model.errors import ProcessError
from dan.ports.session import Backup, RuntimePorts
from dan.program.tools import find_tool
from dan.program.wujiflow import workflow
from dan.runtime.session import Session
from dan.runtime.supervisor import Supervisor
from dan.team.agent_name import agent_name
from dan.team.install import install_record
from dan.team.read_tail import read_tail

ROOT = Path(__file__).resolve().parents[3]


def _open_team(manifest):
    from codeteam2.program import open_team
    return open_team(manifest)


def _open_panes(session):
    from codeteam2.herdr import Herdr
    return Herdr(session)


def _plugin_writer():
    from codeteam2.plugin_ports import register
    return register


def _workspace(team, *, create):
    from dan.scheduler.runtime_workspace import workspace

    return workspace(team, create=create)


def _moot_call(net, tool, arguments):
    from dan.scheduler.moot_call import moot_call

    return moot_call(net, tool, arguments)


def _route_away(*args):
    from dan.program.mail import mail_route

    return mail_route().route_away(*args)


def _archive(path, entries):
    with tarfile.open(path, "w:gz") as archive:
        for entry in entries:
            archive.add(entry, arcname=entry.name)


def _cron_path():
    os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/sbin:/usr/bin:/bin:/sbin:" + os.environ.get("PATH", "")


def prepare_session_environment(*, ssh=True):
    _cron_path()
    # Git over SSH never hangs a loop: a connection that does not open in 20 s, or goes silent for a minute, fails
    # (2026-10-29: after a reboot, an ls-remote opened before the network was up hung the codegraph and aimodel loops
    # for five minutes). Only set when nobody chose their own.
    # A hard cap as well (2026-11-03): after Bob moved to a remote location, five loops' `ls-remote` sat in ssh for
    # 2 h 14 min, keepalives notwithstanding (stuck before the session was up), and every team went deaf. No git ssh
    # call from codeteam lives past 5 minutes; the v2 loop's backups retry hourly (backup_min).
    # Forced, not setdefault (2026-11-04): the herdr server's environment still carried the old value from before the
    # cap, every pane inherited it, and five loops hung again at a passphrase prompt. Anyone's own value without
    # BatchMode is replaced too: a loop must never wait at a prompt.
    _ssh = os.environ.get("GIT_SSH_COMMAND", "")
    if "BatchMode=yes" not in _ssh or "timeout" not in _ssh:
        os.environ["GIT_SSH_COMMAND"] = ("/usr/bin/timeout 300 ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 "
                                         "-o ServerAliveCountMax=4 -o BatchMode=yes")
    # The ssh agent: a herdr pane's SSH_AUTH_SOCK is herdr's forward of the attached terminal's agent, which goes dead
    # ("herdr.sock.unavailable") when no terminal is attached, and ssh then falls back to the locked key file. Use the
    # Mac's own agent (launchd's, which holds the key through the keychain) whenever the herdr one is in place.
    if ssh and "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
        restore_agent(ProcAdapter(), os.environ)


def restore_agent(proc, env):
    """Use launchd's agent for an SSH call with a missing or disconnected forwarded socket."""
    socket = env.get("SSH_AUTH_SOCK", "")
    if socket and "herdr" not in socket:
        return
    try:
        agent = proc.run(["launchctl", "getenv", "SSH_AUTH_SOCK"], stdin=None).text().strip()
    except ProcessError:
        return
    if agent:
        env["SSH_AUTH_SOCK"] = agent


def supervisor(ports=None):
    # Preserve codeteam-rt's cron PATH even when the caller reset PATH after startup.
    _cron_path()
    return Supervisor(ports if ports is not None else runtime_ports())


class LocalRuntime(RuntimePorts):
    @cached_property
    def proc(self):
        return ProcAdapter(runner=lambda *args, **kwargs: self.run(*args, **kwargs))

    @cached_property
    def _flow(self):
        return workflow(files=self.files, proc=self.proc, clock=self.clock)

    history = cached_property(attrgetter("_flow.history"))
    zit_try_lock = cached_property(attrgetter("_flow.zit_try_lock"))


def runtime_ports(*, checkout=ROOT, run=None):
    from dan.adapters.session import spawn_owned

    def start_ssh(cmd, exit_status):
        # Own has validated and pinned the command. Local Git reads never reach this point.
        if "codeteam-own" in ports.env.get("GIT_SSH_COMMAND", ""):
            restore_agent(ports.proc, ports.env)
        return spawn_owned(cmd, exit_status)

    @cache
    def land_module():
        from dan.landing.findings.store import append_findings
        from dan.landing.queue.walls import g1_outside_walls
        from dan.landing.shared.records import team_type
        from dan.program.landing import landing_ports

        landing = landing_ports(checkout / "bin", runtime=ports)
        return SimpleNamespace(Team=team_type(landing), append_findings=partial(append_findings, landing),
                               g1_outside_walls=partial(g1_outside_walls, ports=landing))

    files = LocalFiles()
    clock = SystemClock()
    ports = LocalRuntime(
        files=files, clock=clock,
        agents=Path.home() / "Library" / "LaunchAgents",
        resume_limit=int(os.environ.get("CT_API_RESUME_PER_RUN", "3")),
        read_tail=partial(read_tail, files),
        wall_reader=partial(wall_reader, files),
        backup=Backup(platform.system, mark),
        env=os.environ,
        checkout=checkout,
        python=sys.executable,
        arguments=lambda: sys.argv[1:],
        platform=sys.platform,
        system=platform.system(),
        run=run or subprocess.run,
        command_error=subprocess.CalledProcessError,
        timeout_error=subprocess.TimeoutExpired,
        stdout=lambda: sys.stdout,
        stderr=lambda: sys.stderr,
        read_input=lambda: sys.stdin.read(),
        pid=os.getpid,
        parent_pid=os.getppid,
        kill=lambda pid, sig: os.kill(pid, sig),
        waitpid=lambda pid, flags: os.waitpid(pid, flags),
        spawn_owned=start_ssh,
        replace_process=os.execv,
        which=shutil.which,
        mkdir=Path.mkdir,
        touch=Path.touch,
        rmdir=Path.rmdir,
        copy_tree=shutil.copytree,
        remove_tree=shutil.rmtree,
        walk=os.walk,
        archive=_archive,
        find_tool=find_tool,
        route_away=_route_away,
        open_team=_open_team, open_panes=_open_panes, plugin_writer=_plugin_writer,
        land_module=land_module,
        workspace=_workspace,
        agent_name=agent_name,
        package_rules=(PACKAGE_MARKERS, code_package_folder),
        process_tools=lambda: supervisor(ports),
    )
    return ports


def wall_reader(files):
    # Match the old push-up failure path when the checkout lacks the rules.
    from dan.program.walls import load_walls
    return partial(load_walls, files=files)


def open_session(ports, usage):
    session = Session(ports)
    session.moot_call = _moot_call
    session.land_module = ports.land_module
    session.install_record = partial(install_record, files=ports.files)
    session.usage = usage
    session.API_RESUME_PER_RUN = ports.resume_limit
    session.LAUNCH_AGENTS = ports.agents
    session.AUTO_MODE_ENVIRONMENT = session.launch_environment()
    session.ROLES_DIR = ports.checkout / "roles"
    session.MCP_FILE = ports.checkout / "mcp.json"
    session.WINDOWS_FILE = Path(ports.env.get("CODETEAM_WINDOWS", ports.checkout / "windows.toml"))
    home = session.home()
    launcher = home / ".local/bin/claude-home"
    session.CLAUDE_BIN = (ports.env.get("CODETEAM_CLAUDE_BIN")
                          or (str(launcher) if ports.files.exists(launcher) else None)
                          or ports.which("claude") or str(home / ".local/bin/claude"))
    session.TMUX = ports.which("tmux") or "/opt/homebrew/bin/tmux"
    session.TMUX_SOCKET = ports.env.get("CODETEAM_TMUX_SOCKET", "codeteam-ui")
    return session

"""Session dependencies shared by runtime tests and adapter contracts."""
import sys
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.files import FakeFiles
from dan.paths.env_name import env_name


def _unbound(port, *args, **kwargs):
    raise AssertionError(f"runtime stand-in needs a binding for {port}")


def runtime_ports(shared_files: FakeFiles) -> SimpleNamespace:
    from dan.fakes.git import FakeGit
    from dan.fakes.net import FakeNet
    from dan.fakes.proc import FakeProc
    from dan.fakes.session import CommandFailed, FakeCommand, FakeOwnedSpawn
    from dan.fakes.wuji import FakeWuji
    from dan.hooks.zone_guard.code_package_folder import PACKAGE_MARKERS, code_package_folder
    from dan.ports.session import Backup, SweepState
    from dan.team.agent_name import agent_name
    from dan.team.agent_name_legacy import agent_name_legacy
    from dan.team.read_tail import read_tail
    from dan.wujiflow.api import Workflow

    clock = shared_files.clock
    proc = FakeProc(clock, files=shared_files)
    git = FakeGit(clock, files=shared_files)
    env = {}
    flow = Workflow(git, git, FakeWuji(clock, git=git), shared_files, clock,
                    lambda: env.get(env_name("CODETEAM_MANIFEST"), ""), lambda: (123, "runtime"))

    def rmdir(path):
        if shared_files.list_folder(path):
            raise OSError(f"directory not empty: {path}")
        shared_files.remove_tree(path)

    def remove_tree(path, *, ignore_errors=False):
        if ignore_errors and not shared_files.exists(path):
            return
        shared_files.remove_tree(path)

    ports = SimpleNamespace(
        files=shared_files, clock=clock, proc=proc, run=FakeCommand(proc), net=FakeNet(clock),
        backup=Backup(lambda: "Darwin", list),
        env=env, checkout=Path("/tools"), agents=Path("/agents"), state=SweepState(),
        plugin_writer=None, open_team=None, open_panes=None, stdout=lambda: sys.stdout, stderr=lambda: sys.stderr,
        agent_name=agent_name, agent_name_legacy=agent_name_legacy,
        is_terminal=lambda: False, read_line=lambda: "", read_input=lambda: "",
        command_error=CommandFailed, timeout_error=TimeoutError,
        python="/python", platform="darwin", system="Darwin", arguments=lambda: [],
        pid=lambda: 123, parent_pid=lambda: 1, kill=proc.signal,
        waitpid=partial(_unbound, "waitpid"), replace_process=partial(_unbound, "replace_process"),
        which=lambda name: None,
        mkdir=lambda path, *, parents=False, exist_ok=False: shared_files.ensure_folder(path),
        touch=shared_files.touch, rmdir=rmdir,
        copy_tree=lambda src, dst, *, symlinks=False: shared_files.clone_tree(src, dst),
        remove_tree=remove_tree, walk=lambda path, *, followlinks=False: shared_files.walk(path),
        archive=partial(_unbound, "archive"), find_tool=partial(_unbound, "find_tool"),
        route_away=partial(_unbound, "route_away"), land_module=partial(_unbound, "land_module"),
        workspace=partial(_unbound, "workspace"), process_tools=partial(_unbound, "process_tools"),
        package_rules=(PACKAGE_MARKERS, code_package_folder), resume_limit=3,
        history=flow.history, zit_try_lock=flow.zit_try_lock,
        read_tail=partial(read_tail, shared_files), wall_reader=partial(_unbound, "wall_reader"),
    )
    ports.spawn_owned = FakeOwnedSpawn(proc, ports.stderr)
    return ports

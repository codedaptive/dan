"""Session dependencies shared by runtime tests and adapter contracts."""
import sys
from contextlib import nullcontext
from functools import partial
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.files import FakeFiles
from dan.manifest.agent_name import agent_name
from dan.manifest.agent_name_legacy import agent_name_legacy
from dan.transcripts.read_tail import read_tail

_PACKAGE_MARKERS = ("Cargo.toml", "Package.swift", "pyproject.toml")


def _unbound(port, *args, **kwargs):
    raise AssertionError(f"runtime stand-in needs a binding for {port}")


def _code_package_folder(files, path, repo_root):
    real, root = Path(files.realpath(path)), Path(files.realpath(repo_root))
    if root not in real.parents:
        return None
    if real.name in _PACKAGE_MARKERS and real.parent != root:
        return real.parent
    for folder in (real, *real.parents):
        if folder == root:
            return None
        markers = (folder / name for name in _PACKAGE_MARKERS)
        if any(files.exists(marker) and files.info(marker).is_file for marker in markers):
            return folder


def runtime_ports(shared_files: FakeFiles) -> SimpleNamespace:
    from dan.fakes.git import FakeGit
    from dan.fakes.net import FakeNet
    from dan.fakes.proc import FakeProc
    from dan.fakes.session import CommandFailed, FakeCommand, FakeOwnedSpawn
    from dan.ports.session import Backup, SweepState

    clock = shared_files.clock
    proc = FakeProc(clock, files=shared_files)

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
        git=FakeGit(clock, files=shared_files),
        backup=Backup(lambda: "Darwin", list),
        env={}, checkout=Path("/tools"), agents=Path("/agents"), state=SweepState(),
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
        package_rules=(_PACKAGE_MARKERS, _code_package_folder), resume_limit=3,
        history=lambda manifest=None: "ccwuji", zit_try_lock=lambda repo, zone: nullcontext(),
        read_tail=partial(read_tail, shared_files), wall_reader=partial(_unbound, "wall_reader"),
    )
    ports.spawn_owned = FakeOwnedSpawn(proc, ports.stderr)
    return ports

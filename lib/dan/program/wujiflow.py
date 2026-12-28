"""Compose history ports for the landing and session entries."""

import os
import shlex
import sys

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.adapters.wuji import Wuji
from dan.manifest.lock_wait_deadline import lock_wait_deadline
from dan.model import errors, history, wuji
from dan.paths.fault_log import fault_log_path
from dan.paths.wuji import GIT, ccwuji_binary
from dan.wujiflow.api import Workflow


class LandingHistory(Workflow):
    """History operations and record types used by landing."""

    JjError = errors.JjError
    PublishRefused = errors.PublishRefused
    JoinResult = history.JoinResult
    ZoneMove = history.ZoneMove
    Landing = history.Landing
    STATE_FOLDER = history.STATE_FOLDER
    LOCK_NAME = history.LOCK_NAME
    ZIT_LOCK_PREFIX = history.ZIT_LOCK_PREFIX
    _lock_held = staticmethod(wuji.lock_held)
    _exclusive = Workflow.exclusive
    _try_exclusive = Workflow.try_exclusive


def _lock_wait_bound(files) -> float:
    path = os.environ.get("CODETEAM_MANIFEST", "")
    if not path:
        return lock_wait_deadline({})
    try:
        team = files.read_manifest(files.expanduser(path))
    except (OSError, ValueError):
        team = {}
    return lock_wait_deadline(team)


def workflow(*, proc=None, files=None, clock=None, binary=None):
    files = files or LocalFiles()
    clock = clock or SystemClock()
    proc = proc or ProcAdapter(files=files, clock=clock, home=files.expanduser("~"))
    binary = binary or ccwuji_binary(files.expanduser, files.exists)
    git = GitAdapter(proc, files, env=os.environ, executable=GIT, history=True)
    checkout = GitAdapter(proc, files, env=os.environ, history=True)
    commands = Wuji(proc, files, clock, binary=binary, env=os.environ, history=True,
                    fault_log=fault_log_path(files.expanduser("~")), bound=_lock_wait_bound(files))
    flow = LandingHistory(
        git,
        checkout,
        commands,
        files,
        clock,
        lambda: os.environ.get("CODETEAM_MANIFEST", ""),
        lambda: (os.getpid(), shlex.join(sys.argv)),
    )

    flow._git = git.report
    flow.codeteam_ccwuji = commands.command
    flow.sparse_list = git.sparse_paths
    return flow

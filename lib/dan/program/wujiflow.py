"""Compose history ports for the landing and session entries."""

import os
import shlex
import sys

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.proc import ProcAdapter
from dan.adapters.wuji import Wuji
from dan.model import errors, history, wuji
from dan.paths.wuji import GIT, ccwuji_binary
from dan.team.constants import CT_HOME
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
    ACTOR = wuji.ACTOR
    _lock_held = staticmethod(wuji.lock_held)
    _exclusive = Workflow.exclusive
    _try_exclusive = Workflow.try_exclusive


def workflow(*, proc=None, files=None, clock=None, binary=None, codeteam_home=None):
    files = files or LocalFiles()
    clock = clock or SystemClock()
    proc = proc or ProcAdapter()
    binary = binary or ccwuji_binary(files.expanduser, files.exists)
    git = GitAdapter(proc, files, env=os.environ, executable=GIT, history=True, use_cwd=True)
    checkout = GitAdapter(proc, files, env=os.environ, history=True)
    commands = Wuji(proc, files, clock, binary=binary, env=os.environ, history=True)
    checked_commands = Wuji(proc, files, clock, binary=binary, env=os.environ, history=True, checked=True)
    flow = LandingHistory(
        git,
        checkout,
        checked_commands,
        files,
        clock,
        proc,
        lambda: os.environ.get("CODETEAM_MANIFEST", ""),
        lambda: (os.getpid(), shlex.join(sys.argv)),
        codeteam_home or CT_HOME,
        os.environ,
    )

    flow._git = git.report
    flow.codeteam_ccwuji = commands.command
    flow.sparse_list = git.sparse_paths
    return flow

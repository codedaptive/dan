"""Compose a private command table, history and landing services for each invocation."""
import os
import platform
import shlex
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from functools import cached_property, partial
from itertools import count
from operator import attrgetter
from pathlib import Path

from dan.landing.documents.jobs import DocumentationJobs
from dan.adapters.backup import mark
from dan.adapters.ccjin import Ccjin
from dan.adapters.ccwko import Ccwko
from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.index_backup import SQLiteBackup
from dan.adapters.tool_command import run_tool
from dan.buildq.settlement import runner_jobs as _runner_jobs
from dan.hooks.zone_guard.code_package_folder import code_package_folder
from dan.integration.host_reservation import HostReservation
from dan.integration.loose_owned import loose_owned_tests
from dan.integration.program_modules import program_modules
from dan.integration.reach import reaching_tests
from dan.integration.rit_roots import rit_roots
from dan.integration.serial_results import serial_results
from dan.integration.source_mtimes import source_mtimes
from dan.integration.unscoped_reach import unscoped_reach
from dan.integration.zone_steps import zone_steps
from dan.landing.approval.returns import sent_back_open, sent_back_records
from dan.landing.approval.squash import exit_on_paused
from dan.landing.approval.storage import save_approval
from dan.landing.approval.verify import made_after_approval
from dan.landing.checks.selection import (
    tree_files,
    zone_integration_tests,
)
from dan.landing.checks.timing import record_row
from dan.landing.folders.coordinators import v55_zones, zone_coordinator
from dan.landing.folders.membership import request_partners, zone_set
from dan.landing.folders.partners import (
    join_base,
    not_joined,
    set_partners,
    wuji_base,
    wuji_partner,
)
from dan.landing.folders.sets import cut_partners, ensure_zone_branch
from dan.landing.landing.holds import held_squash_rows, hold_squash, release_squash
from dan.landing.landing.membership import docs_seat_squash, landing_members
from dan.landing.moves.locks import file_lock
from dan.landing.moves.publish import moves_after_lock
from dan.landing.moves.retry import retry_gates_open, retry_zone_moves
from dan.landing.publication.followups import close_published_fixes, commit_header
from dan.landing.publication.rows import published_row
from dan.landing.shared.commands import (
    LAND_TOOL_ENV,
    tool_path,
)
from dan.landing.shared.records import team_type
from dan.landing.validation.local_load import local_load
from dan.paths.local_binary import local_binary
from dan.paths.queue import queue_path
from dan.ports.landing import LandingPorts
from dan.ports.session import Backup, BackupPorts
from dan.program import landing_review, validation
from dan.program.landing_commands import commands
from dan.program.landing_publication import line_buffered_stdout
from dan.program.local_git import LocalServices
from dan.program.tools import find_tool
from dan.program.walls import load_walls
from dan.program.wujiflow import workflow
from dan.program.zone import land_zone as zone_tool
from dan.program.zone import zone_ports
from dan.runtime.exclusions import build_dirs, exclude
from dan.zone.workspace import generated_key as _generated_key


@contextmanager
def manifest_scope(manifest):
    previous = os.environ.get("CODETEAM_MANIFEST")
    os.environ["CODETEAM_MANIFEST"] = os.path.abspath(os.path.expanduser(manifest))
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("CODETEAM_MANIFEST", None)
        else:
            os.environ["CODETEAM_MANIFEST"] = previous


def _bind_promotion_store(ports, team_root: Path) -> None:
    from dan.paths.ccwko_store import ccwko_store

    ports.promotion_store = ccwko_store(team_root)


class LocalLanding(LocalServices, LandingPorts):
    """Only commands using a service pay for its setup, once per invocation."""

    @cached_property
    def proc(self):
        return self._runtime.proc if self._runtime is not None else super().proc

    history = cached_property(lambda self: workflow(files=self.files, proc=self.proc, clock=self.clock))
    workflow = cached_property(attrgetter("history"))
    git_history = cached_property(lambda self: GitAdapter(self.proc, self.files, env=self.environment(), landing=True))
    promotion = cached_property(lambda self: Ccwko(
        self.proc, self.files, local_binary(self.files.expanduser, self.files.exists, "ccwko")))
    feature_policy = cached_property(attrgetter("promotion"))
    git_index = cached_property(attrgetter("history.checkout"))
    commit_files = cached_property(attrgetter("history.commit_files"))
    zit_lock = cached_property(attrgetter("history.zit_lock"))
    history_report = cached_property(attrgetter("history._git"))
    history_git = cached_property(attrgetter("history_report"))
    backup = cached_property(lambda self: SQLiteBackup())
    jin = cached_property(lambda self: Ccjin(self.proc, str(self.here / "ccjin")))

    @cached_property
    def _exclusions(self):
        return BackupPorts(files=self.files, proc=self.proc, backup=Backup(platform.system, mark))

    build_dirs = cached_property(lambda self: partial(build_dirs, self._exclusions))
    exclude = cached_property(lambda self: partial(exclude, self._exclusions))


def landing_ports(here, *, runtime=None, getuid=getattr(os, "getuid", None)):
    """Compose the landing services shared by the entry, manifest checker and session planner."""
    files = runtime.files if runtime is not None else LocalFiles()
    clock = runtime.clock if runtime is not None else SystemClock()
    ports = LocalLanding(
        files=files, clock=clock, here=here, zone_tool_path=here / "zone-tool",
        environment=os.environ.copy, emit=print, stderr=lambda: sys.stderr, python=sys.executable,
        uid=getuid() if getuid is not None else None, manifest_scope=manifest_scope,
        zone_tool=zone_tool, find_tool=find_tool, which=shutil.which, load_walls=partial(load_walls, files=files),
        exclude_build_dirs=lambda path: ports.exclude(ports.build_dirs(path)),
        graph=os.environ.get("CODETEAM_CODEGRAPH") or "codegraph", ting=os.environ.get("CODETEAM_CCTING") or "ccting",
    )
    ports._runtime = runtime
    ports.code_package_folder = code_package_folder
    ports.zone_ports = zone_ports
    if not hasattr(type(ports), "rejection_history"):
        try:
            from dan.adapters.rejection_history_files import RejectionHistoryFiles
        except ModuleNotFoundError as error:
            if error.name != "dan.adapters.rejection_history_files":
                raise
        else:
            ports.rejection_history = RejectionHistoryFiles(files)
    return ports


def open_landing(here):
    ports = landing_ports(here)
    os.environ["PATH"] = tool_path(ports, os.environ.get("PATH"))
    _configure_ssh(ports)
    ports.generated_key = partial(_generated_key, files=ports.files)
    ports.runner_jobs = partial(_runner_jobs, files=ports.files)
    ports.buildq_dir = partial(queue_path, os.environ, os.path.expanduser, lambda: ports.here.parent)
    ports.env = os.environ
    ports.pid = os.getpid()
    ports.command_error = subprocess.CalledProcessError
    ports.run_tool = run_tool
    ports.output = ports.stdout = print
    ports.error = ports.diagnostic = lambda *args, **kwargs: print(*args, file=sys.stderr, **kwargs)
    ports.local_load = partial(local_load, getattr(os, "getloadavg", None))
    ports.docs_queue = partial(DocumentationJobs, ports.files, ports.clock)
    ports.root = ports.here.parent
    ports.entry = ports.here / "codeteam-land"
    ports.home = Path.home()
    ports.land_tool_env = LAND_TOOL_ENV
    ports.stage_sequence = count()
    ports.reservation_said = set()
    ports.capacity_driver = validation.CAPACITY_DRIVER
    ports.localtime = time.localtime
    ports.team = team_type(ports, partial(_bind_promotion_store, ports))
    ports.reservations = partial(HostReservation, ports=ports)
    ports.program_modules = partial(program_modules, ports=ports)
    ports.bin_dir = ports.here
    ports.cwd = Path.cwd
    ports.child_env = landing_review.child_env
    ports.parallelism = os.cpu_count() or 1
    ports.runner = landing_review.RUN_ALL
    ports.timeout_error = subprocess.TimeoutExpired
    ports.reaching_tests = partial(reaching_tests, ports=ports)
    ports.loose_owned_tests = partial(loose_owned_tests, ports=ports)
    ports.rit_roots = partial(rit_roots, files=ports.files)
    ports.zone_steps = partial(zone_steps, find_tool=find_tool)
    ports.source_mtimes = partial(source_mtimes, files=ports.files)
    ports.unscoped_reach = partial(unscoped_reach, ports=ports)
    ports.ensure_zone_branch = partial(ensure_zone_branch, ports)
    ports.exit_on_paused = partial(exit_on_paused, ports)
    ports.join_base = partial(join_base, ports)
    ports.landing_members = landing_members
    ports.not_joined = partial(not_joined, ports)
    ports.record_row = record_row
    ports.request_partners = partial(request_partners, ports)
    ports.set_partners = partial(set_partners, ports)
    ports.tree_files = partial(tree_files, ports)
    ports.try_exclusive = partial(file_lock, ports, wait=False)
    ports.v55_zones = v55_zones
    ports.wuji_base = partial(wuji_base, ports)
    ports.wuji_partner = wuji_partner
    ports.zone_coordinator = zone_coordinator
    ports.zone_integration_tests = partial(zone_integration_tests, ports)
    ports.zone_set = partial(zone_set, ports)
    ports.close_published_fixes = partial(close_published_fixes, ports)
    ports.commit_header = partial(commit_header, ports)
    ports.docs_seat_squash = partial(docs_seat_squash, ports)
    ports.file_lock = partial(file_lock, ports)
    ports.made_after_approval = partial(made_after_approval, ports)
    ports.published_row = partial(published_row, ports)
    ports.save_approval = partial(save_approval, ports)
    ports.sent_back_records = partial(sent_back_records, ports)
    ports.line_buffered_stdout = line_buffered_stdout
    ports.cut_partners = partial(cut_partners, ports)
    ports.held_squash_rows = partial(held_squash_rows, ports)
    ports.hold_squash = partial(hold_squash, ports)
    ports.moves_after_lock = partial(moves_after_lock, ports)
    ports.release_squash = partial(release_squash, ports)
    ports.retry_gates_open = partial(retry_gates_open, ports)
    ports.retry_zone_moves = partial(retry_zone_moves, ports)
    ports.sent_back_open = partial(sent_back_open, ports)
    ports.serial_results = serial_results
    ports.dispatch = lambda: (ports.team, commands(ports))
    return ports


def _configure_ssh(ports, *, environ=os.environ, os_name=os.name):
    own = str(ports.here / "codeteam-own")
    ssh = environ.get("GIT_SSH_COMMAND", "")
    ports.own = own
    command = (
        "ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 "
        "-o ServerAliveCountMax=4 -o BatchMode=yes"
    )
    if os_name == "nt":
        keep = "BatchMode=yes" in ssh and "timeout" not in ssh and "codeteam-own" not in ssh
    else:
        keep = "BatchMode=yes" in ssh and "timeout" in ssh and "codeteam-own" in ssh
        command = f"{shlex.quote(own)} /usr/bin/timeout 900 {command}"
    if not keep:
        environ["GIT_SSH_COMMAND"] = command

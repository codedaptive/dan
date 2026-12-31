"""Compose a private command table, history and landing services for each invocation."""
import os
import platform
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cached_property, partial
from itertools import count
from operator import attrgetter
from pathlib import Path

from dan.landing.documents.jobs import DocumentationJobs
from dan.adapters.backup import mark
from dan.adapters.ccjin import Ccjin
from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.adapters.git import GitAdapter
from dan.adapters.index_backup import SQLiteBackup
from dan.adapters.term_handlers import term_handlers
from dan.adapters.tool_command import run_tool
from dan.buildq.settlement import runner_jobs as _runner_jobs
from dan.hooks.zone_guard.code_package_folder import code_package_folder
from dan.integration.carried_check import carried_check
from dan.integration.diff_plus_lines import diff_plus_lines
from dan.integration.failing_test_callees import failing_test_callees as _batch_callees
from dan.integration.host_reservation import HostReservation
from dan.integration.interface_blast import interface_blast
from dan.integration.itest_lock import itest_lock
from dan.integration.keep_stage2_records import keep_stage2_records
from dan.integration.lane_branch_head import lane_branch_head
from dan.integration.lane_cleanup_landing import lane_cleanup_landing
from dan.integration.lane_entry_moved import lane_entry_moved
from dan.integration.lane_entry_refused import lane_entry_refused
from dan.integration.lane_hold_moved import lane_hold_moved
from dan.integration.lane_hold_moved_owed import lane_hold_moved_owed
from dan.integration.loose_owned import loose_owned_tests
from dan.integration.merged_base import merged_base
from dan.integration.merged_landing import merged_landing
from dan.integration.program_modules import program_modules
from dan.integration.reach import reaching_tests
from dan.integration.reach_answer import reach_answer
from dan.integration.recheck_at import recheck_at
from dan.integration.refresh_lanes import refresh_lanes
from dan.integration.rit_roots import rit_roots
from dan.integration.seed_zones import seed_zones
from dan.integration.serial_results import serial_results
from dan.integration.source_mtimes import source_mtimes
from dan.integration.unlanded_commits import unlanded_commits
from dan.integration.warm_itest import warm_itest
from dan.integration.zone_steps import zone_steps
from dan.landing.approval.returns import sent_back_open, sent_back_records
from dan.landing.approval.squash import exit_on_paused
from dan.landing.approval.storage import save_approval
from dan.landing.approval.verify import made_after_approval
from dan.landing.checks.selection import (
    tree_files,
    zone_integration_tests,
)
from dan.landing.checks.slots import check_slot_steps
from dan.landing.checks.timing import record_row
from dan.landing.folders.coordinators import (
    v54_orc_refusal,
    v55_zones,
    zone_coordinator,
)
from dan.landing.folders.membership import request_partners, zone_set
from dan.landing.folders.partners import (
    join_base,
    not_joined,
    wuji_base,
)
from dan.landing.folders.sets import ensure_zone_branch
from dan.landing.landing.documentation import (
    code_read_docs,
    doc_fix_crew_docs,
    doc_fix_crew_refusal,
)
from dan.landing.landing.holds import (
    held_squash_rows,
    hold_squash,
    hold_stamp,
    release_squash,
)
from dan.landing.landing.membership import docs_seat_squash, landing_members
from dan.landing.feature_store import FeatureStore
from dan.landing.landing_manifests import LandingManifests
from dan.landing.local_feature_results import LocalFeatureResults
from dan.landing.local_features import LocalFeatures
from dan.landing.moves.locks import file_lock
from dan.landing.moves.publish import moves_after_lock
from dan.landing.moves.retry import retry_gates_open, retry_zone_moves
from dan.landing.publication.followups import close_published_fixes, commit_header
from dan.landing.publication.rows import published_row
from dan.landing.review.findings_local import LocalFindings
from dan.landing.review.findings_store import FindingsPort
from dan.landing.shared.commands import (
    LAND_TOOL_ENV,
    tool_path,
)
from dan.landing.shared.open_orders_local import LocalOpenOrders
from dan.landing.shared.records import team_type
from dan.paths.env_name import env_name
from dan.paths.queue import queue_path
from dan.ports.landing import LandingPorts
from dan.ports.session import Backup, BackupPorts
from dan.program import land_queue, landing_review, validation
from dan.program.landing_commands import commands
from dan.program.landing_publication import line_buffered_stdout
from dan.program.local_git import LocalServices
from dan.program.tools import checked_git_dir, find_tool, text_command
from dan.program.walls import load_walls
from dan.program.wujiflow import workflow
from dan.program.zone import land_zone as zone_tool
from dan.program.zone import zone_ports
from dan.runtime.exclusions import build_dirs, exclude
from dan.zone.workspace import generated_key as _generated_key


class LocalLanding(LocalServices, LandingPorts):
    """Only commands using a service pay for its setup, once per invocation."""

    @cached_property
    def proc(self):
        return self._runtime.proc if self._runtime is not None else super().proc

    history = cached_property(lambda self: workflow(files=self.files, proc=self.proc, clock=self.clock))
    workflow = cached_property(attrgetter("history"))
    git_history = cached_property(lambda self: GitAdapter(self.proc, self.files, env=self.environment(), landing=True))
    git_index = cached_property(attrgetter("history.checkout"))
    commit_files = cached_property(attrgetter("history.commit_files"))
    commit_of = cached_property(attrgetter("history.commit_of"))
    zit_lock = cached_property(attrgetter("history.zit_lock"))
    history_report = cached_property(attrgetter("history._git"))
    history_git = cached_property(attrgetter("history_report"))
    backup = cached_property(lambda self: SQLiteBackup())
    jin = cached_property(lambda self: self._jin(self.clock.new_sid()))
    features = property(attrgetter("_manifests.current.features"),
                        lambda self, value: setattr(self._manifests.current, "features", value))
    feature_results = property(attrgetter("_manifests.current.feature_results"))

    def _jin(self, operation_id: str) -> Ccjin:
        from dan.adapters.ting_sync import TingSync

        return Ccjin(self.proc, str(self.here / "ccjin"), slot=True,
                     sync=TingSync(self.proc, operation_id=operation_id))

    @contextmanager
    def jin_operation(self, operation_id: str) -> Iterator[None]:
        previous = vars(self).get("jin")
        self.jin = self._jin(operation_id)
        try:
            yield
        finally:
            if previous is None:
                del self.jin
            else:
                self.jin = previous

    @cached_property
    def findings_store(self) -> FindingsPort:
        return LocalFindings(self)

    @cached_property
    def _exclusions(self):
        return BackupPorts(files=self.files, proc=self.proc, backup=Backup(platform.system, mark))

    build_dirs = cached_property(lambda self: partial(build_dirs, self._exclusions))
    exclude = cached_property(lambda self: partial(exclude, self._exclusions))
    unlanded_commits = cached_property(lambda self: partial(unlanded_commits, proc=self.proc))
    carried_check = cached_property(lambda self: partial(carried_check, commits=self.unlanded_commits))
    lane_branch_head = cached_property(lambda self: partial(lane_branch_head, proc=self.proc))
    interface_blast = cached_property(lambda self: partial(interface_blast, run=partial(text_command, proc=self.proc)))

    @cached_property
    def warm_itest(self):
        return partial(warm_itest, files=self.files, git_dir=partial(checked_git_dir, proc=self.proc), copy=shutil.copy)

    @cached_property
    def _batch(self):
        query = partial(text_command, proc=self.proc, timeout=60)
        callees = partial(_batch_callees, run=query, find_tool=find_tool, ports=self)
        return land_queue.batch_services(self, callees)

    land_one = cached_property(attrgetter("_batch.land_one"))
    queue_batch = cached_property(attrgetter("_batch.queue_batch"))
    moved_line = cached_property(attrgetter("_batch.moved_line"))
    recheck_slow_report = cached_property(attrgetter("_batch.recheck_slow_report"))
    open_orders = cached_property(LocalOpenOrders)


def _team_type(ports):
    class Team(team_type(ports)):
        features = cached_property(lambda self: LocalFeatures(
            FeatureStore(ports.files, self.dir / "features.json", ports.file_lock)))
        feature_results = cached_property(lambda self: LocalFeatureResults(
            FeatureStore(ports.files, self.dir / "feature-results.json", ports.file_lock)))

        def __init__(self, manifest, create=True):
            super().__init__(manifest, create)
            ports._manifests.teams[self.manifest] = self

    return Team


def landing_ports(here, *, runtime=None):
    """Compose the landing services shared by the entry, manifest checker and session planner."""
    files = runtime.files if runtime is not None else LocalFiles()
    clock = runtime.clock if runtime is not None else SystemClock()
    manifests = LandingManifests(files)
    ports = LocalLanding(
        files=files, clock=clock, here=here, zone_tool_path=here / "zone-tool",
        environment=os.environ.copy, emit=partial(print, flush=True), stderr=lambda: sys.stderr, python=sys.executable,
        uid=os.getuid(), manifest_scope=manifests.scope,
        zone_tool=zone_tool, find_tool=find_tool, which=shutil.which, load_walls=partial(load_walls, files=files),
        exclude_build_dirs=lambda path: ports.exclude(ports.build_dirs(path)),
        graph=os.environ.get(env_name("CODETEAM_CODEGRAPH")) or "codegraph",
        ting=os.environ.get(env_name("CODETEAM_CCTING")) or "ccting",
    )
    ports._runtime = runtime
    ports._manifests = manifests
    ports.code_package_folder = code_package_folder
    ports.zone_ports = zone_ports
    return ports


def open_landing(here):
    ports = landing_ports(here)
    os.environ["PATH"] = tool_path(ports, os.environ.get("PATH", "/usr/bin:/bin"))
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
    ports.local_load = lambda: os.getloadavg()[0]
    ports.docs_queue = partial(DocumentationJobs, ports.files, ports.clock)
    ports.root = ports.here.parent
    ports.entry = ports.here / "codeteam-land"
    ports.home = Path.home()
    ports.land_tool_env = LAND_TOOL_ENV
    ports.stage_sequence = count()
    ports.reservation_said = set()
    ports.capacity_driver = validation.CAPACITY_DRIVER
    ports.localtime = time.localtime
    ports.team = _team_type(ports)
    ports.reservations = partial(HostReservation, ports=ports)
    ports.program_modules = partial(program_modules, ports=ports)
    ports.refresh_lanes = partial(refresh_lanes, ports=ports)
    ports.bin_dir = ports.here
    ports.cwd = Path.cwd
    ports.child_env = landing_review.child_env
    ports.parallelism = os.cpu_count() or 1
    ports.runner = landing_review.RUN_ALL
    ports.timeout_error = subprocess.TimeoutExpired
    ports.keep_stage2_records = partial(keep_stage2_records, ports=ports)
    ports.reaching_tests = partial(reaching_tests, ports=ports)
    ports.loose_owned_tests = partial(loose_owned_tests, ports=ports)
    ports.lane_cleanup_landing = partial(lane_cleanup_landing, ports=ports)
    ports.lane_entry_refused = partial(lane_entry_refused, ports=ports)
    ports.lane_hold_moved = partial(lane_hold_moved, ports=ports)
    ports.rit_roots = partial(rit_roots, files=ports.files)
    ports.zone_steps = partial(zone_steps, find_tool=find_tool)
    ports.merged_base = partial(merged_base, environment=ports.environment)
    ports.source_mtimes = partial(source_mtimes, files=ports.files)
    ports.itest_lock = partial(itest_lock, files=ports.files)
    ports.reach_answer = partial(reach_answer, ports=ports)
    ports.seed_zones = partial(seed_zones, run=lambda argv: text_command(argv, proc=ports.proc, timeout=60).stdout)
    ports.ensure_zone_branch = partial(ensure_zone_branch, ports)
    ports.exit_on_paused = partial(exit_on_paused, ports)
    ports.join_base = partial(join_base, ports)
    ports.landing_members = landing_members
    ports.not_joined = partial(not_joined, ports)
    ports.record_row = record_row
    ports.request_partners = partial(request_partners, ports)
    ports.tree_files = partial(tree_files, ports)
    ports.try_exclusive = partial(file_lock, ports, wait=False)
    ports.v55_zones = v55_zones
    ports.wuji_base = partial(wuji_base, ports)
    ports.set_partners = ports.wuji_partner = ports.cut_partners = None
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
    ports.check_slot_steps = partial(check_slot_steps, ports)
    ports.code_read_docs = code_read_docs
    ports.doc_fix_crew_docs = doc_fix_crew_docs
    ports.doc_fix_crew_refusal = doc_fix_crew_refusal
    ports.held_squash_rows = partial(held_squash_rows, ports)
    ports.hold_squash = partial(hold_squash, ports)
    ports.hold_stamp = hold_stamp
    ports.moves_after_lock = partial(moves_after_lock, ports)
    ports.release_squash = partial(release_squash, ports)
    ports.retry_gates_open = partial(retry_gates_open, ports)
    ports.retry_zone_moves = partial(retry_zone_moves, ports)
    ports.sent_back_open = partial(sent_back_open, ports)
    ports.v54_orc_refusal = partial(v54_orc_refusal, ports)
    ports.diff_plus_lines = diff_plus_lines
    ports.lane_entry_moved = lane_entry_moved
    ports.lane_hold_moved_owed = lane_hold_moved_owed
    ports.merged_landing = merged_landing
    ports.recheck_at = recheck_at
    ports.serial_results = serial_results
    ports.term_handlers = term_handlers
    ports.dispatch = lambda: (ports.team, commands(ports))
    return ports


def _configure_ssh(ports):
    own = str(ports.here / "codeteam-own")
    ssh = os.environ.get("GIT_SSH_COMMAND", "")
    ports.own = own
    if "BatchMode=yes" not in ssh or "timeout" not in ssh or "codeteam-own" not in ssh:
        os.environ["GIT_SSH_COMMAND"] = (
            f"{shlex.quote(own)} /usr/bin/timeout 900 ssh -o ConnectTimeout=20 "
            "-o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes"
        )

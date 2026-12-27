"""Common zone selection and reporting rules. Host-dependent operations take explicit file inputs."""
from copy import copy
from functools import partial
from pathlib import Path
from dan.buildq.job_port import job_port
from dan.buildq.launch import start_runner
from dan.buildq.log_answered import log_answered
from dan.buildq.queue import queue_lock, store_job
from dan.buildq.settlement import settled_env
from dan.buildq.slot.fault_folder import fault_folder
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.failures.runs import lane_count_lines, lane_leg_no_run, lane_leg_ran, lane_ran_no_tests, lane_shows_ran
from dan.paths.lane import lane_rel_path, lane_tail_paths
from dan.paths.moves import folder_kind
from dan.paths.worktree import tree_busy
from dan.testsel.kinds import kinds_mode
from dan.timefmt.build_seconds import BuildClock, build_part
from dan.timefmt.hang import HangWatch, settings
from dan.zone.selection import child_command, dir_paths, shell_skip_kind
from dan.zone.workspace import cargo_package_folders


def _lock_wait_fault(ports, error, reason=None, *, job=None, **keywords) -> None:
    named = copy(ports)
    named.cwd = Path(fault_folder(ports, job))
    lock_wait_fault(named, error, reason, **keywords)


class ZoneRules:
    hang_watch = HangWatch
    hang_settings = staticmethod(settings)
    build_clock = BuildClock
    build_part = staticmethod(build_part)
    start_runner = staticmethod(start_runner)
    cargo_package_folders = staticmethod(cargo_package_folders)
    folder_kind = staticmethod(folder_kind)
    kinds_mode = staticmethod(kinds_mode)
    lane_count_lines = staticmethod(lane_count_lines)
    lane_ran_no_tests = staticmethod(lane_ran_no_tests)
    lane_shows_ran = staticmethod(lane_shows_ran)
    lane_leg_ran = staticmethod(lane_leg_ran)
    lane_leg_no_run = staticmethod(lane_leg_no_run)
    shell_skip_kind = staticmethod(shell_skip_kind)
    queue_lock = staticmethod(queue_lock)
    lock_wait_fault = staticmethod(_lock_wait_fault)
    store_job = staticmethod(store_job)
    settled_env = staticmethod(settled_env)

    def __init__(self, files):
        self.dir_paths = partial(dir_paths, emit=print)
        runner = Path(__file__).resolve().parents[3] / "bin/zone-pytest"
        self.child_command = partial(child_command, kind_runner=str(runner), emit=print)
        self.log_answered = partial(log_answered, files, crlf=False)
        self.lane_rel_path = partial(lane_rel_path, canonical=files.resolve)
        self.lane_tail_paths = partial(lane_tail_paths, canonical=files.resolve)
        self._job_port = partial(job_port, files=files, cache={})

    def tree_busy(self, jobs, job):
        return tree_busy(jobs, job, self._job_port)

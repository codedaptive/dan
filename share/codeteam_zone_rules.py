"""Common zone selection and reporting rules. Host-dependent operations take explicit file inputs."""
from functools import partial

from dan.buildq.launch import start_runner
from dan.buildq.log_answered import log_answered
from codeteam_build_clock import BuildClock
from codeteam_build_part import build_part
from codeteam_cargo_folders import cargo_package_folders
from codeteam_child_command import child_command
from codeteam_dir_paths import dir_paths
from codeteam_folder_kind import folder_kind
from codeteam_hang import HangWatch, settings
from codeteam_jj_git_noise import jj_git_noise
from dan.buildq.job_port import job_port
from codeteam_kinds_mode import kinds_mode
from dan.buildq.queue import queue_lock, store_job
from codeteam_settled_env import settled_env
from codeteam_shell_gate import shell_skip_kind
from codeteam_tree_busy import tree_busy
from lane_count_lines import lane_count_lines
from lane_leg_no_run import lane_leg_no_run
from lane_leg_ran import lane_leg_ran
from lane_ran_no_tests import lane_ran_no_tests
from lane_rel_path import lane_rel_path
from lane_shows_ran import lane_shows_ran
from lane_tail_paths import lane_tail_paths


class ZoneRules:
    hang_watch = HangWatch
    hang_settings = staticmethod(settings)
    build_clock = BuildClock
    git_noise = staticmethod(jj_git_noise)
    build_part = staticmethod(build_part)
    start_runner = staticmethod(start_runner)
    cargo_package_folders = staticmethod(cargo_package_folders)
    child_command = staticmethod(child_command)
    dir_paths = staticmethod(dir_paths)
    folder_kind = staticmethod(folder_kind)
    kinds_mode = staticmethod(kinds_mode)
    lane_count_lines = staticmethod(lane_count_lines)
    lane_ran_no_tests = staticmethod(lane_ran_no_tests)
    lane_shows_ran = staticmethod(lane_shows_ran)
    lane_leg_ran = staticmethod(lane_leg_ran)
    lane_leg_no_run = staticmethod(lane_leg_no_run)
    shell_skip_kind = staticmethod(shell_skip_kind)
    queue_lock = staticmethod(queue_lock)
    store_job = staticmethod(store_job)
    settled_env = staticmethod(settled_env)

    def __init__(self, files):
        self.log_answered = partial(log_answered, files, crlf=False)
        self.lane_rel_path = partial(lane_rel_path, canonical=files.resolve)
        self.lane_tail_paths = partial(lane_tail_paths, canonical=files.resolve)
        self._job_port = partial(job_port, files=files, cache={})

    def tree_busy(self, jobs, job):
        return tree_busy(jobs, job, self._job_port)

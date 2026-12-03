"""The runner's constants: classes and their shares, budget, quick lane, nice, hang kill delay, raises before a job
settles, the answered-from-record line."""
import re

# "land": the landing gate's tests (codeteam-land, spec v5 §4): offered a start before every other class, with a
# guaranteed share; leads' own runs wait behind it (Bob, 2026-11-06). Ahead of every class comes the team guarantee
# (Bob 2026-11-17, D555): a team with a job waiting and nothing running starts its job first (Runner.next_job), then
# the quick lane (below).
CLASSES = ("land", "full", "post", "pre", "dev")  # start order: a class earlier here is offered a start first
SHARES = {"land": (2, 0), "full": (1, 1), "post": (1, 2), "pre": (1, 2), "dev": (1, 0)}   # (guaranteed, ceiling); 0 = none
DEFAULT_BUDGET = 6
# The quick lane (production D618, 87e7bb3; Bob 2026-11-22): jobs that take seconds start beside the budget, up to
# QUICK_MAX at once, so a cargo build of seconds does not wait behind builds of minutes. A cargo slot job is quick, and
# a run job is quick when its median wall time over at least 3 recorded runs is under QUICK_WALL_S seconds (is_quick).
QUICK_MAX = 4
QUICK_WALL_S = 60
# Scheduling priority by class (nice): the gate first, leads' own builds last (2026-11-09).
CLASS_NICE = {"land": 0, "full": 2, "post": 5, "pre": 5, "dev": 10}
# A hung run job gets SIGKILL this many seconds after TERM, on a later decision; the runner never sleeps for it.
KILL_AFTER = 10
# A job whose own work raised in this many decisions in a row settles: a queued one settles broken; a running one
# settles once its process is over, by the ordinary rules (a ccjin job by its exit, a hang-stopped one with its hung
# reason, any other by its fresh record or the record zone-test answered it from), broken with the error where it has no
# such record or settling it raises (a slot job broken with the error). One raise can be a passing state (a file caught
# mid-change), a run of them is the job itself.
JOB_RAISES = 3
# What `zone-tool test --cached/--single` prints when it answers from an existing record instead of running (an exact
# hit, or a hit that restamped the record). It is zone-tool's first non-wait line after any leading --single wait
# lines; the same words after any other output are the test's own (a crashed run that printed them, or a nested
# `zone-tool job submit --cached`), and prove nothing about this job.
ANSWERED = re.compile(r"zone-test: (PASS|FAIL|TIMEOUT) at \d\d:\d\d already recorded")
SINGLE_WAIT = "zone-test: a run is already going in this worktree; waiting for its result"
LINE_BYTES = 512

UNITS = {"K": 1 / 1024, "M": 1, "G": 1024, "T": 1024 * 1024}

REQUIRED = ("ticket", "kind", "class", "state", "key", "command", "submitted")

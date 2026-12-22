"""The runner's constants: classes and their shares, budget, quick lane, nice, hang kill delay, raises before a job
settles."""

CLASSES = ("land", "full", "post", "pre", "dev")
SHARES = {"land": (2, 0), "full": (1, 1), "post": (1, 2), "pre": (1, 2), "dev": (1, 0)}
DEV_CCJIN_SHARE = 2
DEFAULT_BUDGET = 6
LONG_MAX = 1
QUICK_MAX = 4
QUICK_WALL_S = 60
# Scheduling priority by class (nice): the gate first, leads' own builds last (2026-11-09).
CLASS_NICE = {"land": 0, "full": 2, "post": 5, "pre": 5, "dev": 10}
KILL_AFTER = 10
SLOT_SILENCE_MINUTES = 20
SLOT_WALL_MINUTES = 90
SLOT_G7_WALL_MINUTES = 180
# A job whose own work raised in this many decisions in a row settles: a queued one settles broken; a running one
# settles once its process is over, by the ordinary rules (a ccjin job by its exit, a hang-stopped one with its hung
# reason, any other by its fresh record or the record zone-test answered it from), broken with the error where it has no
# such record or settling it raises (a slot job broken with the error). One raise can be a passing state (a file caught
# mid-change), a run of them is the job itself.
JOB_RAISES = 3
JIN_REPEATS = 3
RUNNER_LOG_MAX_BYTES = 1_048_576

UNITS = {"K": 1 / 1024, "M": 1, "G": 1024, "T": 1024 * 1024}

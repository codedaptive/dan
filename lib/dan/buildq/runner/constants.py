"""The runner's constants: classes and their shares, budget, quick lane, nice, hang kill delay, raises before a job
settles."""

CLASSES = ("land", "full", "post", "pre", "dev")
SHARES = {"land": (2, 0), "full": (1, 1), "post": (1, 2), "pre": (1, 2), "dev": (1, 0)}
DEV_CCJIN_SHARE = 2
DEFAULT_BUDGET = 6
DEFAULT_CORES = 8
LONG_MAX = 1
QUICK_MAX = 4
QUICK_WALL_S = 60
CLASS_NICE = {"land": 0, "full": 2, "post": 5, "pre": 5, "dev": 10}
KILL_AFTER = 10
SLOT_SILENCE_MINUTES = 20
SLOT_WALL_MINUTES = 90
SLOT_G7_WALL_MINUTES = 180
JOB_RAISES = 3
JIN_REQUEUES = 3
RUNNER_LOG_MAX_BYTES = 1_048_576

UNITS = {"K": 1 / 1024, "M": 1, "G": 1024, "T": 1024 * 1024}

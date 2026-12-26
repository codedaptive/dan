from __future__ import annotations

from dan.paths.program_name import program_name

API_RESUME_LINE = (f"{program_name('codeteam')}: your last request was refused by the API "
                   "({err}), and it has had time to cool down. "
                   "Carry on with the work in progress where it stopped. If it is refused again, end your turn; "
                   f"{program_name('codeteam')} tries again later.")

SWEEP_BRANCH_KINDS = ("worktree-*", "unit/*", "wo/*")
CRON_JOBS = ("wake", "patrol", "sweep", "sweep-accepted", "sweep-branches", "rotate")

SCRATCH_AGE_HOURS = 6
TOOL_CHECK_PREFIX = "dan-tool-check-"
CHECK_PREFIXES = ("dan-proof-", "dan-zit-", "dan-base-reds-", TOOL_CHECK_PREFIX)

LAND_TMP_AGE_HOURS = 24
BUILD_DIRS = ("cargo-target", ".build")
BUILD_IDLE_HOURS = 6

# Request and unit worktrees' build output goes after 2 h idle (2026-11-05: tessera's 12 request worktrees held
# 10-14 GB each, 220 GB in all, with incremental builds on). Standing worktrees keep theirs: warm clones it.
REQUEST_BUILD_IDLE_HOURS = 2

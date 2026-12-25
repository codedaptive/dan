from __future__ import annotations

# A session whose last turn ended on an API error (a 429 from the proxy: "all credentials
# ... cooling down", an overload) sits at its prompt for good: nothing in Claude Code
# retries it, and it has no mail to be woken for (Bob, 2026-10-24: lanes never resumed after
# hitting API limits). Each wake looks for those and types a resume line, with backoff
# (5, 10, 20, 40, 60 min) and at most API_RESUME_PER_RUN sessions per run, so a cooled-down
# pool is not hit by every session at once.

API_RESUME_LINE = ("codeteam: your last request was refused by the API ({err}), and it has had time to cool down. "
                   "Carry on with the work in progress where it stopped. If it is refused again, end your turn; "
                   "codeteam tries again later.")

SWEEP_BRANCH_KINDS = ("worktree-*", "unit/*", "wo/*")
CRON_JOBS = ("wake", "tick", "patrol", "sweep", "sweep-accepted", "sweep-branches", "rotate")

SCRATCH_AGE_HOURS = 6

# The landing tool's TMPDIR (codeteam-land team_env: <worktree_root>/land/tmp) keeps whatever its test runs leave behind.
# An entry untouched for a day goes (Orc-Codeteam-jj #4091: 9,065 folders, 2.1 GB, the oldest two days old,
# on that team alone). Lock files stay however old: a build tool may hold one there (SwiftPM's per-build-folder locks).
LAND_TMP_AGE_HOURS = 24
BUILD_DIRS = ("cargo-target", ".build")
BUILD_IDLE_HOURS = 6

# Request and unit worktrees' build output goes after 2 h idle (2026-11-05: tessera's 12 request worktrees held
# 10-14 GB each, 220 GB in all, with incremental builds on). Standing worktrees keep theirs: warm clones it.
REQUEST_BUILD_IDLE_HOURS = 2

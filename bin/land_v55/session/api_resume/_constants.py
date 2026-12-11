"""bin/codeteam's module-level values of its API-error resume section (settings, texts, caches), in its source order,
kept in one file rather than one each; bind writes every name in __all__ into bin/codeteam's namespace."""
from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

__all__ = ('API_RESUME_PER_RUN', 'API_RESUME_LINE', 'SWEEP_BRANCH_KINDS', 'CRON_JOBS', 'LAUNCH_AGENTS',
           'SCRATCH_AGE_HOURS', 'LAND_TMP_AGE_HOURS', 'BUILD_DIRS', 'BUILD_IDLE_HOURS',
           'REQUEST_BUILD_IDLE_HOURS', '_CWDS', '_REMOTE_HEADS',)


# A session whose last turn ended on an API error (a 429 from the proxy: "all credentials
# ... cooling down", an overload) sits at its prompt for good: nothing in Claude Code
# retries it, and it has no mail to be woken for (Bob, 2026-10-24: lanes never resumed after
# hitting API limits). Each wake looks for those and types a resume line, with backoff
# (5, 10, 20, 40, 60 min) and at most API_RESUME_PER_RUN sessions per run, so a cooled-down
# pool is not hit by every session at once.
API_RESUME_PER_RUN = int(host.os.environ.get("CT_API_RESUME_PER_RUN", "3"))
API_RESUME_LINE = ("codeteam: your last request was refused by the API ({err}), and it has had time to cool down. "
                   "Carry on with the work in progress where it stopped. If it is refused again, end your turn; "
                   "codeteam tries again later.")

# Branch kinds codeteam itself makes, and so may delete once their work has landed:
# a request lead's worktree-<name> (the WorktreeCreate hook), a feature's unit/<lane>/<f>, and a v5.4 work order's
# wo/<zone>/<wo> (codeteam-land cuts it, and the loop's backup mirrors it to GitHub; landing and wo-retire delete only
# the local branch: Orc-Moot #3867, #3992, D355). Under [land] v55 the sweep also deletes a landed branch of these
# kinds from GitHub's refs/backup/<branch> (S-23, Orc #5083), and a leftover refs/backup/branches/<b> whose branch is gone
# here and whose tip is in the base, and the refs/backup/req/<zone>/rwt-<name> copy of a finished ccwuji request (a
# req/ branch is no kind above and is never deleted by the sweep, here or as refs/heads on GitHub).
# Every other branch outside the rule (release lines, snap/*, pin/*, hand-made ones) is only
# reported (patrol, branch-audit); a person decides.
SWEEP_BRANCH_KINDS = ("worktree-*", "unit/*", "wo/*")
CRON_JOBS = ("wake", "tick", "patrol", "sweep", "sweep-accepted", "sweep-branches", "rotate")
LAUNCH_AGENTS = host.Path.home() / "Library" / "LaunchAgents"
SCRATCH_AGE_HOURS = 6

# The landing tool's TMPDIR (codeteam-land team_env: <worktree_root>/land/tmp) keeps whatever its test runs leave behind.
# An entry untouched for a day goes (Orc-Codeteam-jj #4091, D395: 9,065 folders, 2.1 GB, the oldest two days old,
# on that team alone). Lock files stay however old: a build tool may hold one there (SwiftPM's per-build-folder locks).
LAND_TMP_AGE_HOURS = 24
BUILD_DIRS = ("cargo-target", ".build")
BUILD_IDLE_HOURS = 6

# Request and unit worktrees' build output goes after 2 h idle (2026-11-05: tessera's 12 request worktrees held
# 10-14 GB each, 220 GB in all, with incremental builds on). Standing worktrees keep theirs: warm clones it.
REQUEST_BUILD_IDLE_HOURS = 2
_CWDS = None
_REMOTE_HEADS = {}

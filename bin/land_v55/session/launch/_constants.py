"""bin/codeteam's module-level values of its launch section (settings, texts, caches), in its source order, kept in one
file rather than one each; bind writes every name in __all__ into bin/codeteam's namespace."""
from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

__all__ = ('TERMINAL_LAUNCH_MIN_INTERVAL_SECONDS', '_terminal_launch_lock', '_last_terminal_launch',
           'AUTO_MODE_ENVIRONMENT',)


# LIFTED (micro-wormhole.py): minimum seconds between terminal launches.
# Ghostty 1.3.1's surface allocator returned error.OutOfMemory under rapid
# window creation, and the failure was invisible because Popen returned
# successfully. Terminal.app replaced Ghostty; the pacing stays because it
# costs seconds and the failure it prevents is silent.
TERMINAL_LAUNCH_MIN_INTERVAL_SECONDS = 10
_terminal_launch_lock = host.threading.Lock()
_last_terminal_launch = 0.0
AUTO_MODE_ENVIRONMENT = [
    "Organization: Bob's own software (codedaptive). Primary use: software development by a team "
    "of Claude Code sessions run by codeteam on this Mac.",
    "Source control: the local bare repositories under /Users/bob/devlop/.repos/ and their worktrees "
    "under /Users/bob/devlop/team-*/, and the GitHub org codedaptive (all repos under it). All are "
    "private and trusted.",
    "Org-specific CLIs: /Users/bob/devlop/codeteam/bin/codeteam is the team's own workflow tool. "
    "Its unit, squash, pull-down, push-up, ready, retire, backup, say, watch and await commands are "
    "the routine steps a lane is told to run by its role file. In `codeteam push-up ... -f NAME`, "
    "-f means --feature, not force.",
    "Additional context: the branches exchange, integration and lane/* are shared by design: every "
    "lane pushes its reviewed features to exchange with codeteam push-up. Squash-merging a "
    "worktree-* branch into the lane's own worktree, committing, and pushing it up is the normal "
    "accept step after the reviewers (Adams, Kong) pass it. Work recovered from "
    "/Users/bob/devlop/codeteam/saved/ bundles is this repository's own earlier work, saved by Bob.",
]

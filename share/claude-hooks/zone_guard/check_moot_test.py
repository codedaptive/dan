import os

from zone_guard.config import SWT
from zone_guard.deny import deny
from zone_guard.refuses_run import refuses_run
from zone_guard.resolve import resolve
from zone_guard.worktree_root import worktree_root


def check_moot_test(words, cwd):
    cwd = cwd or SWT
    root = worktree_root(cwd)
    for w in words[1:]:
        if "/" in w and not w.startswith("-") and not w.startswith("$"):
            base = str(root) if (root and not os.path.isabs(w)) else cwd
            p = resolve(w, base)
            if refuses_run(p):
                deny(f"moot-test on `{w}`", ask=(p, "run"))

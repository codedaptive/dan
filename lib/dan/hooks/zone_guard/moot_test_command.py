import os


from dan.hooks.words.config import RUN_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.refuses_run import refuses_run
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.worktree_root import worktree_root


def check_moot_test(ctx, words, cwd):
    cwd = cwd or ctx.SWT
    root = worktree_root(ctx, cwd)
    for w in words[1:]:
        if "/" in w and not w.startswith("-") and not w.startswith("$"):
            base = str(root) if (root and not os.path.isabs(w)) else cwd
            p = resolve(ctx, w, base)
            if refuses_run(ctx, p):
                deny(f"{RUN_ROUTE}moot-test on `{w}`", ask=(p, "run"))

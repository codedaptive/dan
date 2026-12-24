import os

from dan.hooks.words.config import DIR_HELPERS, RUN_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.refuses_run import refuses_run
from dan.hooks.zone_guard.resolve import resolve


def check_dir_helper(ctx, words, cwd):
    cwd = cwd or ctx.SWT
    i = next((j for j, w in enumerate(words) if os.path.basename(w) in DIR_HELPERS), None)
    if i is None:
        return
    tool = os.path.basename(words[i])
    target = next((w for w in words[i + 1:] if not w.startswith("-")), None)
    if target is None or "$" in target or "`" in target:
        return
    p = resolve(ctx, target, cwd)
    if refuses_run(ctx, p):
        deny(f"{RUN_ROUTE}`{tool}` on `{target}`", ask=(p, "run"))

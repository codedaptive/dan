import os

from zone_guard.config import DIR_HELPERS, SWT
from zone_guard.deny import deny
from zone_guard.refuses_run import refuses_run
from zone_guard.resolve import resolve


def check_dir_helper(words, cwd):
    cwd = cwd or SWT
    i = next((j for j, w in enumerate(words) if os.path.basename(w) in DIR_HELPERS), None)
    if i is None:
        return
    tool = os.path.basename(words[i])
    target = next((w for w in words[i + 1:] if not w.startswith("-")), None)
    if target is None or "$" in target or "`" in target:
        return
    p = resolve(target, cwd)
    if refuses_run(p):
        deny(f"`{tool}` on `{target}`", ask=(p, "run"))

import os

from zone_guard.config import SWT
from zone_guard.deny import deny
from zone_guard.refuses_run import refuses_run
from zone_guard.resolve import resolve


def check_build_tool(words, cwd):
    cwd = cwd or SWT
    tool = os.path.basename(words[0])
    sub = next((w for w in words[1:] if not w.startswith("-") and not w.startswith("+")), "")
    if tool != "xcodebuild" and sub not in ("test", "build", "run", "bench", "nextest", "check", "clippy"):
        return
    where = cwd
    for i, w in enumerate(words):
        if w in ("--manifest-path", "--package-path", "-project", "-workspace") and i + 1 < len(words):
            where = resolve(words[i + 1], cwd)
        elif w.startswith("--manifest-path=") or w.startswith("--package-path="):
            where = resolve(w.split("=", 1)[1], cwd)
    if refuses_run(where):
        deny(f"`{tool} {sub}` in `{where}`", ask=(where, "run"))

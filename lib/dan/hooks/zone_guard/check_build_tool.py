import os


from dan.hooks.words.config import RUN_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.refuses_run import refuses_run
from dan.hooks.zone_guard.resolve import resolve


def check_build_tool(ctx, words, cwd):
    cwd = cwd or ctx.SWT
    tool = os.path.basename(words[0])
    sub = next((w for w in words[1:] if not w.startswith("-") and not w.startswith("+")), "")
    if tool != "xcodebuild" and sub not in ("test", "build", "run", "bench", "nextest", "check", "clippy"):
        return
    where = cwd
    for i, w in enumerate(words):
        if w in ("--manifest-path", "--package-path", "-project", "-workspace") and i + 1 < len(words):
            where = resolve(ctx, words[i + 1], cwd)
        elif w.startswith("--manifest-path=") or w.startswith("--package-path="):
            where = resolve(ctx, w.split("=", 1)[1], cwd)
    if refuses_run(ctx, where):
        deny(f"{RUN_ROUTE}`{tool} {sub}` in `{where}`", ask=(where, "run"))

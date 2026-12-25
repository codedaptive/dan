import os
from collections.abc import Mapping

from dan.hooks.words.cargo_subcommand import cargo_subcommand
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.cargo_alias import cargo_alias
from dan.hooks.zone_guard.refuses_run import refuses_run
from dan.hooks.zone_guard.resolve import resolve


def check_build_tool(ctx, words: list[str], cwd: str | None, envs: Mapping[str, str] | None = None) -> None:
    tool = os.path.basename(words[0])
    if tool == "cargo":
        words = cargo_alias(ctx, words, cwd, envs or {})
    cwd = cwd or ctx.SWT
    args = words[1:]
    sub = cargo_subcommand(args) if tool == "cargo" else next(
        (w for w in args if not w.startswith(("-", "+"))), ""
    )
    if tool != "xcodebuild" and sub not in ("test", "build", "run", "bench", "nextest", "check", "clippy"):
        return
    where = cwd
    for i, w in enumerate(words):
        if w in ("--manifest-path", "--package-path", "-project", "-workspace") and i + 1 < len(words):
            where = resolve(ctx, words[i + 1], cwd)
        elif w.startswith("--manifest-path=") or w.startswith("--package-path="):
            where = resolve(ctx, w.split("=", 1)[1], cwd)
    if refuses_run(ctx, where):
        deny(f"`{tool} {sub}` in `{where}`", ask=(where, "run"))

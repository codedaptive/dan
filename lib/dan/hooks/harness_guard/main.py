import json
from pathlib import Path


from dan.hooks.harness_guard.deny import deny
from dan.hooks.harness_guard.harness_roots import harness_roots
from dan.hooks.harness_guard.refusal import refusal


def main(ctx):
    if not ctx.MANIFEST or Path(ctx.MANIFEST).stem == "codeteam":
        return
    try:
        data = json.load(ctx.stdin)
    except ValueError:
        return
    except RecursionError as e:   # input nested past json's limit: refused, as a check's RecursionError is below
        deny(ctx, _unreadable(e))
    try:
        what = refusal(ctx, data.get("tool_name", ""), data.get("tool_input") or {}, data.get("cwd") or ctx.cwd,
                       harness_roots(ctx))
    except (ValueError, RecursionError) as e:   # uncaught, Python exits 1, which Claude Code treats as non-blocking
        what = _unreadable(e)
    if what:
        deny(ctx, what)


def _unreadable(e):
    """The refusal for an input the guard raised e on while reading or judging it."""
    return (f"the harness guard cannot read the input ({type(e).__name__}: {e}), such as a path holding a NUL byte "
            f"or a command nested too deep to judge")

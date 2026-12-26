import json

from dan.hooks.harness_guard.harness_roots import harness_roots
from dan.hooks.harness_guard.refusal import refusal
from dan.hooks.pretool_deny import pretool_deny
from dan.paths.manifest_stem import manifest_stem
from dan.paths.program_name import program_name


def main(ctx):
    if not ctx.MANIFEST or manifest_stem(ctx.MANIFEST) == "codeteam":
        return
    try:
        data = json.load(ctx.stdin)
    except ValueError:
        return
    except RecursionError as e:
        _deny(ctx, _unreadable(e))
    try:
        what = refusal(ctx, data.get("tool_name", ""), data.get("tool_input") or {}, data.get("cwd") or ctx.cwd,
                       harness_roots(ctx))
    except (ValueError, RecursionError) as e:
        what = _unreadable(e)
    if what:
        _deny(ctx, what)


def _deny(ctx, what):
    reason = (f"Refused: {what}. That is, or may be, the harness ({program_name('codeteam')}, the agent catalog, role files, Claude and herdr "
              f"settings), not your team's product. Don't change it, propose changes to it, or ask about it. If it "
              f"is wrong or missing, write one line in your status saying what, and carry on with the product. If it "
              f"truly blocks the product, say so in one line to your orchestrator, who sends one REQUEST to creator "
              f"with what is wrong, the evidence and the cost; creator lists it for the product's owner, and only what "
              f"the owner approves is acted on.")
    ctx.output(pretool_deny(reason))
    raise SystemExit(0)


def _unreadable(e):
    """The refusal for an input the guard raised e on while reading or judging it."""
    return (f"the harness guard cannot read the input ({type(e).__name__}: {e}), such as a path holding a NUL byte "
            f"or a command nested too deep to judge")

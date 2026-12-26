from dan.hooks.words.shell_text import code_only
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.moot_allowed import moot_allowed
from dan.hooks.zone_guard.read_tools import READ_TOOLS
from dan.hooks.zone_guard.ting_tool import ting_tool

DIRECTOR_REFUSAL = (
    "a Director seat is read-only: {name} refused. Use Read, Glob, Grep, ToolSearch, "
    "the task list, Ting, moot reads, "
    "report filing, journal and facts, or Bash for codeteam2 status, codeteam-question and codeteam2 say "
    "to your orchestrator, a designer, Bob or creator."
)


def director_refusal(ctx, name: str, inp: dict, cwd: str) -> str | None:
    if name in READ_TOOLS or moot_allowed(name or "") or ting_tool(name or ""):
        return None
    if name == "Bash":
        command = inp.get("command", "")
        if any(mark in command for mark in ("`", "$", "<<", "<(", ">(")):
            return DIRECTOR_REFUSAL.format(name=name)
        try:
            tokens(command)
            if ">" not in code_only(command):
                return None
        except ValueError:
            pass
    return DIRECTOR_REFUSAL.format(name=name)

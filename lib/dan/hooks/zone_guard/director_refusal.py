from dan.hooks.words.shell_text import code_only
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.moot_allowed import moot_allowed

DIRECTOR_REFUSAL = (
    "a Director seat is read-only: {name} refused. Use Read, Glob, Grep, ToolSearch, "
    "the task list, Ting, moot reads, "
    "report filing, journal and facts, or Bash for codeteam2 status, codeteam-question and codeteam2 say "
    "to your orchestrator, a designer, Bob or creator."
)


def _ting_allowed(name: str) -> bool:
    match name.split("__"):
        case ["mcp", server, _] if "ccting" in server:
            return True
    return False


def director_refusal(ctx, name: str, inp: dict, cwd: str) -> str | None:
    if (name in ("Read", "Glob", "Grep", "ToolSearch",
                 "TaskCreate", "TaskUpdate", "TaskList", "TaskGet")
            or moot_allowed(name or "") or _ting_allowed(name or "")):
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

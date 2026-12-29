"""PreToolUse on Bash, every team: a command holding a shell loop is refused with rule 6's reason (Bob's ruling on
Q-rm-check, creator #4554, 2026-11-16).

Claude Code's own check stops a compound command it cannot rule rm out of ("Dangerous rm operation not ruled out")
with a dialog, even under bypassPermissions, and the lead then waits for Bob (Orc-Mortar #4546). Refusing the loop
first gives the lead the reason at once: it rewrites the command and no dialog comes. This hook never approves
anything; every other call goes on unchanged, and so does any call whose input it cannot read."""
import json
from collections.abc import Callable

from dan.hooks.pretool_deny import pretool_deny


REASON = "Rule 6: one plain command per shell call; use the Grep and Glob tools for searches."


def decide(raw: str, *, report_parser_failure: Callable[[ImportError], None] | None = None) -> str:
    """The hook's stdout for one call's input: the refusal, or "" to let the call through."""
    try:
        data = json.loads(raw)
        command = (data.get("tool_input") or {}).get("command") if data.get("tool_name") == "Bash" else None
        if not isinstance(command, str):
            return ""
        try:
            from dan.hooks.shell_loop_guard.loops import has_loop
        except Exception as error:
            parser = "dan.hooks.shell_loop_guard.loops"
            failure = ImportError(f"{parser}: {type(error).__name__}: {error}", name=parser)
            if report_parser_failure is not None:
                try:
                    report_parser_failure(failure)
                except Exception:
                    pass
            raise failure from error
        if not has_loop(command):
            return ""
    except ImportError:
        raise
    except Exception:
        return ""
    return pretool_deny(REASON)

from dan.hooks.session import Session
from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.zone_guard.memory_agent import memory_agent
from dan.hooks.zone_guard.memory_file_refusal import memory_file_refusal
from dan.hooks.zone_guard.memory_rule import memory_rule
from dan.hooks.zone_guard.memory_tool import memory_tool
from dan.hooks.zone_guard.resolve import resolve


def memory_call_refusal(ctx: Session, name: object, inp: object, cwd: str) -> str | None:
    if not isinstance(name, str):
        return None
    if name == "Read":
        if not isinstance(inp, dict):
            raise ValueError("tool_input is not an object")
        path = inp.get("file_path") or ""
        if not path:
            return None
        why = memory_file_refusal(ctx, str(resolve(ctx, path, cwd)), "read")
        return f"{PKG_ROUTE}Read of {why}" if why else None
    found = memory_tool(name)
    if found is None:
        return None
    scope, kind = found
    action = "read" if (scope, kind) == ("repo", "read") else "read-write"
    rule = memory_rule(
        lambda *a, **kw: ctx.ports.memory_check(*a, **kw), scope, "decision", action,
        target=None, agent=memory_agent(ctx),
    )
    if rule is None:
        return None
    return f"{PKG_ROUTE}`{name}` is a MOOT {scope} tool ({action}): {rule} (herdr-core §10.8.3)"

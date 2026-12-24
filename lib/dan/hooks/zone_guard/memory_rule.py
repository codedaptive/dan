from collections.abc import Callable


def memory_rule(
    check: Callable[..., str | None], scope: str, kind: str, action: str, *, target: str | None, agent: str | None,
) -> str | None:
    if agent == "":
        return "the payload names no agent type, so the memory check cannot narrow this subagent"
    try:
        return check(scope, kind, action, target=target, agent=agent)
    except Exception as exc:
        return f"the memory check failed: {exc}"

from dan.hooks.agent_effort_guard.harness_of import harness_of
from dan.model.harness import BrokenRule, Harness, Setting, resolve

_BLANKET = "CLAUDE_CODE_SUBAGENT_MODEL"


def resolve_call(ctx, tool_name: str, inp: dict) -> BrokenRule | None:
    """The routing rule this agent call breaks, or None when it breaks none or names no model."""
    harness = harness_of(tool_name)
    settings = [Setting("agent", harness, inp.get("model") or None)]
    if harness is Harness.CLAUDE_CODE and ctx.env.get(_BLANKET):
        settings.append(Setting(_BLANKET, harness, ctx.env[_BLANKET]))
    if all(setting.model is None for setting in settings):
        return None
    result = resolve(settings, {}, {harness})
    return result if isinstance(result, BrokenRule) else None

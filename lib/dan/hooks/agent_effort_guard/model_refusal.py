from pathlib import Path

from dan.hooks.agent_effort_guard import bakeoff
from dan.hooks.agent_effort_guard.plugin_agent_file import plugin_agent_file
from dan.hooks.session import Session
from dan.model.route import route


_OVERRIDE = "CLAUDE_CODE_SUBAGENT_MODEL"


def _file_model(text: str) -> str | None:
    lines = text.splitlines()
    if lines[:1] != ["---"]:
        return None
    try:
        end = lines.index("---", 1)
    except ValueError:
        return None
    for line in lines[1:end]:
        if line.startswith("model:"):
            value = line.removeprefix("model:").strip()
            if len(value) >= 2 and value[0] in "'\"" and value[-1] == value[0]:
                value = value[1:-1].strip()
            return value
    return None


def _agent_file_model(ctx: Session, d: dict, agent: str) -> tuple[str | None, str]:
    config = Path(ctx.expanded(ctx.env.get("CLAUDE_CONFIG_DIR") or "~/.claude"))
    plugin, separator, name = agent.partition(":")
    if separator:
        text, path = plugin_agent_file(ctx, config, plugin, name)
        return _file_model(text), str(path)
    if "/" in agent or "\\" in agent:
        return None, ""
    for folder in (Path(d.get("cwd") or ctx.cwd) / ".claude", config):
        path = folder / "agents" / f"{agent}.md"
        try:
            text = ctx.ports.files.read_text(path)
        except OSError:
            continue
        return _file_model(text), str(path)
    return None, ""


def _route_refusal(ctx: Session, agent: str, model: str | None, source: str) -> str | None:
    if not model or model == "inherit":
        return None
    try:
        route("claude", model, role=agent, parent="claude", routing=ctx.TEAM.get("routing"))
    except ValueError as error:
        return f"Refused: {agent} would run on model {model!r} (from {source}): {error}."
    return None


def _bakeoff_mismatch(agent: str, override: str | None, given: str | None) -> str | None:
    if agent != bakeoff.BAKEOFF_AGENT or override == given:
        return None
    if any(model in (None, "", "inherit") for model in (override, given)):
        return None
    return (f"Refused: {agent} would run on model {override!r} (from {_OVERRIDE}), not its given model "
            f"{given!r} (from the call's model): the bake-off would compare the wrong model.")


def model_refusal(ctx: Session, d: dict) -> str | None:
    inp = d.get("tool_input") or {}
    agent = inp.get("subagent_type")
    if not isinstance(agent, str) or not agent:
        return None
    override, given = ctx.env.get(_OVERRIDE), inp.get("model")
    reason = (_route_refusal(ctx, agent, override, _OVERRIDE)
              or _route_refusal(ctx, agent, given, "the call's model")
              or _bakeoff_mismatch(agent, override, given))
    if reason:
        return reason
    try:
        model, source = _agent_file_model(ctx, d, agent)
    except OSError as error:
        plugin = agent.partition(":")[0]
        return f"Refused: {agent}: plugin '{plugin}' has no readable agent file ({error})."
    return _route_refusal(ctx, agent, model, source)

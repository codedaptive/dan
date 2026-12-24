from pathlib import Path

from dan.hooks.agent_effort_guard import bakeoff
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


def _resolve(ctx: Session, d: dict, inp: dict, agent: str) -> tuple[str | None, str]:
    if model := ctx.env.get(_OVERRIDE):
        return model, _OVERRIDE
    if agent == bakeoff.BAKEOFF_AGENT and inp.get("model"):
        return inp["model"], "the bake-off's model"
    if any(separator in agent for separator in ("/", "\\", ":")):
        return None, ""
    project = Path(d.get("cwd") or ctx.cwd) / ".claude"
    user = Path(ctx.expanded(ctx.env.get("CLAUDE_CONFIG_DIR") or "~/.claude"))
    for folder in (project, user):
        path = folder / "agents" / f"{agent}.md"
        try:
            text = ctx.ports.files.read_text(path)
        except OSError:
            continue
        return _file_model(text), str(path)
    return None, ""


def model_refusal(ctx: Session, d: dict) -> str | None:
    inp = d.get("tool_input") or {}
    agent = inp.get("subagent_type")
    if not isinstance(agent, str) or not agent:
        return None
    model, source = _resolve(ctx, d, inp, agent)
    if not model or model == "inherit":
        return None
    try:
        route("claude", model, role=agent, parent="claude", routing=ctx.TEAM.get("routing"))
    except ValueError as error:
        return f"Refused: {agent} would run on model {model!r} (from {source}): {error}."
    return None

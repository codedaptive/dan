"""Agent-file model lines for the R5 roster.

Levels: ruling R5 (Designer-Model docs/RULINGS.md, R5 table), the only levels role-tuning setups use. Name forms:
ledger/reports/how-to-call-models-2026-10-29.md ("The recipe for an agent file"). The general form, used for the GPT
rows, is `model: <name>(<level>)[1m]` with `effort: <same level>`, so the name suffix and output_config.effort never
disagree; `[1m]` makes Claude Code assume a 1M window. The rows that depart from it, and why:

- Claude models: Claude Code recognizes the name and its window, so the model is the plain name, no suffix.
- Grok and the Qwens: not 1M models, so no `[1m]`; their window is set by CLAUDE_CODE_MAX_CONTEXT_TOKENS in env.
- glm-5.3-flash: effort reaches it only through the `effort:` line, so `<name>[1m]` with no level suffix.
- Default-only models (R5: no level had a reliable effect): no level suffix and no `effort:` line.
"""
from __future__ import annotations

from dataclasses import dataclass, field

_FIVE = ("low", "medium", "high", "xhigh", "max")
# Grok's levels per the recipe (its top is xhigh; it has no medium or max).
_GROK = ("low", "high", "xhigh")

_CLAUDE = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5")
_GPT = ("gpt-6.1-sol", "gpt-6.1-terra", "gpt-6-luna")
# R5 default-only models: no level had a reliable effect, so they run once per round at their default.
_DEFAULT_1M = ("deepseek-flash", "deepseek-v4-pro", "glm-5.3")
_DEFAULT_QWEN = ("qwen3.8-max", "qwen3.8-flash")

# Windows from the recipe's "Windows" section: the providers' stated limits.
_GROK_CTX = {"CLAUDE_CODE_MAX_CONTEXT_TOKENS": "500000"}
_QWEN_CTX = {"CLAUDE_CODE_MAX_CONTEXT_TOKENS": "983616"}


@dataclass(frozen=True)
class ModelLine:
    model_field: str                 # the agent file's `model:` value
    effort_field: str | None         # the agent file's `effort:` value; None means the line is left out
    env: dict = field(default_factory=dict)  # extra run environment
    effort_label: str = "default"    # what results carry: the level, or "default" for default-only models


def _levelled(model: str, level, allowed: tuple[str, ...]) -> str:
    if level not in allowed:
        raise ValueError(f"{model}: level {level!r} not in R5 levels {allowed}")
    return level


def model_line(model: str, level) -> ModelLine:
    """The model line for `model` at `level`. Raises ValueError for a model outside R5 or a level outside its row."""
    if model in _CLAUDE:
        lv = _levelled(model, level, _FIVE)
        return ModelLine(model, lv, {}, lv)
    if model in _GPT:
        lv = _levelled(model, level, _FIVE)
        return ModelLine(f"{model}({lv})[1m]", lv, {}, lv)
    if model == "grok-4.7":
        lv = _levelled(model, level, _GROK)
        return ModelLine(f"{model}({lv})", lv, dict(_GROK_CTX), lv)
    if model == "glm-5.3-flash":
        # Effort reaches GLM-5.3-Flash only through output_config (the effort: line), not the name suffix.
        lv = _levelled(model, level, _FIVE)
        return ModelLine(f"{model}[1m]", lv, {}, lv)
    if model in _DEFAULT_1M or model in _DEFAULT_QWEN:
        if level not in (None, "default"):
            raise ValueError(f"{model}: default only under R5, got level {level!r}")
        if model in _DEFAULT_1M:
            return ModelLine(f"{model}[1m]", None, {}, "default")
        return ModelLine(model, None, dict(_QWEN_CTX), "default")
    raise ValueError(f"{model}: not an R5 model")


# The spec's first-round setups, in order. The first is the baseline: the production change-reviewer's model and level
# (its agent file has `model: gpt-6.1-sol(xhigh)`), in the recipe's form with [1m] added.
FIRST_ROUND = [
    ("gpt-6.1-sol", "xhigh"),
    ("claude-opus-5-5", "xhigh"),
    ("gpt-6.1-terra", "max"),
    ("deepseek-flash", None),
]

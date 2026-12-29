"""The run of one crew brief: a Claude model through `claude -p`, a Grok model through `grok -p`, a GPT model through
`codex exec` unless a harness is named, and any other on the named harness, else through `claude -p`."""
from __future__ import annotations

from collections.abc import Collection, Mapping
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.harness.broken_rule import BrokenRule
from dan.model.harness.family_of import family_of
from dan.model.harness.harness import Harness
from dan.model.harness.resolve import resolve
from dan.model.harness.setting import Setting
from dan.model.process import Result
from dan.ports.proc import Proc

_BINARIES = {Harness.CLAUDE_CODE: "claude", Harness.CODEX: "codex", Harness.AGY: "agy", Harness.GROK: "grok"}


class RouteRefusal(ProcessError):
    """The route gave no successful run; `refusal` is the fixed identifier of the reason."""

    def __init__(self, message: str, refusal: str):
        super().__init__(message)
        self.refusal = refusal


def _harness(model: str, named: Harness | None) -> Harness:
    family = family_of(model)
    if family == "anthropic":
        return Harness.CLAUDE_CODE
    if model.lower().split("-")[0] == "grok":
        return Harness.GROK
    return named or (Harness.CODEX if family == "openai" else Harness.CLAUDE_CODE)


def _argv(home: Path, model: str, prompt: str, named: Harness | None,
          narrow: Mapping[str, Collection[Harness]]) -> list[str]:
    harness = _harness(model, named)
    if harness is Harness.CODEX and family_of(model) is None:
        raise RouteRefusal(f"{model} unavailable: an unclassified model never runs on Codex", "unclassified-on-codex")
    selection = resolve([Setting("crew", harness, model)], narrow, (harness,))
    if isinstance(selection, BrokenRule):
        raise RouteRefusal(f"{model} unavailable: {selection.reason}", selection.rule)
    program = str(home / ".local/bin" / _BINARIES[harness])
    if harness in (Harness.AGY, Harness.GROK):
        return [program, "--model", model, "-p", prompt]
    return [program, "exec" if harness is Harness.CODEX else "-p", "--model", model, "--", prompt]


def team_crew_route(proc: Proc, model: str, prompt: str, *, retries: int = 0, fallback_model: str | None = None,
                    home: Path, harness: Harness | None = None,
                    narrow: Mapping[str, Collection[Harness]] | None = None) -> Result:
    """Return the first successful run, trying each model 1 + retries times. `harness` names the harness for `model`
    alone, and a Claude or Grok model keeps its own whatever is named. `narrow` is the manifest's allowed harnesses.
    A Claude model never falls back to another vendor's, and a program that cannot run ends the route. Raise
    RouteRefusal naming the model as unavailable otherwise. Raise ValueError on negative retries."""
    if retries < 0:
        raise ValueError(f"retries must not be negative: {retries}")
    attempts = [(model, harness)]
    if fallback_model and (family_of(model) != "anthropic" or family_of(fallback_model) == "anthropic"):
        attempts.append((fallback_model, None))
    for selected, named in attempts:
        argv = _argv(home, selected, prompt, named, narrow or {})
        for _ in range(retries + 1):
            try:
                result = proc.run(argv)
            except ProcessError as exc:
                raise RouteRefusal(f"{selected} unavailable: {exc}", "launch-failed") from exc
            if not result.returncode:
                return result
    raise RouteRefusal(f"{selected} unavailable: {argv[0]} exited {result.returncode}", "nonzero-exit")

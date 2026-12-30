from pathlib import Path

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.model.harness import Harness
from dan.model.process import Result
from dan.team.team_crew_route import team_crew_route
from dan.team.team_route_refusal import RouteRefusal


@pytest.mark.parametrize("model,retries,fallback_model,exit_codes,expected,unavailable,harness,narrow,refusal", [
    pytest.param("claude-sonnet-4-5", 0, None, [0], [("claude", "claude-sonnet-4-5")], False, None, {}, None, id="initial-claude"),
    pytest.param("grok-4", 0, None, [0], [("grok", "grok-4")], False, "grok", {"other": ("grok",)}, None, id="initial-grok"),
    pytest.param("gemini-helium-high", 0, None, [0], [("agy", "gemini-helium-high")], False, "agy", {}, None, id="initial-agy"),
    pytest.param("unclassified-model", 0, None, [0], [("claude", "unclassified-model")], False, None, {}, None, id="unclassified-default"),
    pytest.param("unclassified-model", 0, None, [0], [("claude", "unclassified-model")], False, None,
                 {"other": ("claude_code",)}, None, id="unclassified-narrow"),
    pytest.param("claude-sonnet-4-5", 1, None, [1, 0],
                 [("claude", "claude-sonnet-4-5")] * 2, False, None, {}, None, id="retry-claude"),
    pytest.param("gpt-5.4", 0, "claude-opus-4-5", [1, 0],
                 [("codex", "gpt-5.4"), ("claude", "claude-opus-4-5")], False, None, {}, None, id="fallback-to-claude"),
    pytest.param("claude-sonnet-4-5", 0, "gpt-5.4", [0], [], True, None, {}, "launch-failed", id="claude-unavailable-no-codex"),
    pytest.param("claude-sonnet-4-5", 0, None, [1], [("claude", "claude-sonnet-4-5")], False, None, {},
                 "nonzero-exit", id="nonzero-exit"),
    pytest.param("unclassified-model", 0, None, [], [], False, "codex", {},
                 "unclassified-on-codex", id="unclassified-on-codex"),
    pytest.param("gpt-5.4", 0, None, [], [], False, "grok", {}, "route", id="incompatible-route"),
    pytest.param("gpt-5.4", 0, None, [], [], False, None, {"openai": ("claude_code",)},
                 "manifest-narrow", id="manifest-narrow"),
])
def test_team_crew_route(model, retries, fallback_model, exit_codes, expected, unavailable, harness, narrow, refusal):
    proc = FakeProc(FakeClock())
    results = iter(exit_codes)
    if not unavailable:
        proc.programs["/synthetic/.local/bin/claude"] = lambda invocation: (0, Result(next(results)))
    proc.programs["/synthetic/.local/bin/codex"] = lambda invocation: (0, Result(next(results)))
    proc.programs["/synthetic/.local/bin/grok"] = lambda invocation: (0, Result(next(results)))
    proc.programs["/synthetic/.local/bin/agy"] = lambda invocation: (0, Result(next(results)))
    prompt = "Review this crew request."
    options = {}
    if harness:
        options["harness"] = Harness(harness)
    if narrow:
        options["narrow"] = {family: tuple(Harness(value) for value in values) for family, values in narrow.items()}

    if refusal:
        with pytest.raises(RouteRefusal) as exc:
            team_crew_route(proc, model, prompt, retries=retries, fallback_model=fallback_model,
                            home=Path("/synthetic"), **options)
        assert exc.value.refusal == refusal
    else:
        team_crew_route(proc, model, prompt, retries=retries, fallback_model=fallback_model,
                        home=Path("/synthetic"), **options)

    invocations = [process.invocation for process in proc.processes.values()]
    assert [call.argv[0] for call in invocations] == [f"/synthetic/.local/bin/{binary}" for binary, _ in expected]
    for call, (binary, selected_model) in zip(invocations, expected):
        argv = call.argv
        assert prompt in argv
        assert any(argv[index:index + 2] == (flag, selected_model)
                   for index in range(len(argv)) for flag in ("--model", "-m"))
        if binary in ("claude", "grok", "agy"):
            assert "-p" in argv

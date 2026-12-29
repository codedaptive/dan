# codechi:test zut
import re
from contextlib import nullcontext

import pytest

from dan.model.model_refused import ModelRefused
from dan.model.route import route


AIMODEL = {
    "families": ["gpt", "agy"],
    "agy_roles": ["request-lead-neon", "port-coder-neon", "security-reviewer"],
    "agy_role_model": "gemini-4-neon-high",
    "fallback_families": ["gpt"],
}
AGY_MODELS = [
    "gemini-4-neon-low", "gemini-4-neon-medium", "gemini-4-neon-high", "gemini-4-neon-xhigh",
    "gemini-helium-low", "gemini-helium-medium", "gemini-helium-high", "gemini-helium-xhigh",
]
BAD_MODELS = [
    "neon", "helium", "gemini-pro-orchestrator-neon", "unknown", "gpt-6.2-sol", "gpt-6.1-sol(neon)",
    *AGY_MODELS,
]
BAD_MODEL_HARNESSES = {
    "neon": (), "helium": (), "gemini-pro-orchestrator-neon": (), "unknown": (),
    "gpt-6.2-sol": (), "gpt-6.1-sol(neon)": (),
    "gemini-4-neon-low": ("agy",), "gemini-4-neon-medium": ("agy",),
    "gemini-4-neon-high": ("agy",), "gemini-4-neon-xhigh": ("agy",),
    "gemini-helium-low": ("agy",), "gemini-helium-medium": ("agy",),
    "gemini-helium-high": ("agy",), "gemini-helium-xhigh": ("agy",),
}
HARNESSES = [("claude", "--model"), ("codex", "-m")]
GPT_ERROR = "only an explicit approved GPT model is allowed"


@pytest.mark.parametrize(
    "harness,model,options,reason,fields",
    [
        pytest.param(h, "gpt-6.3-astra", {"fallback": m, "routing": AIMODEL}, "invalid fallback", (m, "fallback", BAD_MODEL_HARNESSES[m]), id=f"{h}-fallback-{m}")
        for h, _ in HARNESSES for m in BAD_MODELS
    ] + [
        pytest.param("agy", m, {"parent": "agy", "routing": AIMODEL}, None, None, id=f"agy-parent-{m}")
        for m in AGY_MODELS
    ] + [
        pytest.param("agy", "gpt-6.3-astra", {"routing": AIMODEL}, "unknown agy model", ("gpt-6.3-astra", "primary", ("claude", "codex")), id="agy-gpt"),
        pytest.param("agy", "gemini-4-neon-high", {"fallback": "gpt-6.3-astra", "routing": AIMODEL}, "agy cannot fall back", None, id="agy-fallback"),
        pytest.param("claude", "claude-opus-5-5", {}, None, None, id="claude-opus"),
        pytest.param("claude", "claude-opus-5-5[1m]", {}, None, None, id="claude-opus-context"),
        pytest.param("claude", "gpt-6.1-sol-high", {}, "model not allowed in this harness", ("gpt-6.1-sol-high", "primary", ()), id="claude-gpt-suffix"),
        pytest.param("claude", "claude-opus-5-5(high)", {}, "model not allowed in this harness", ("claude-opus-5-5(high)", "primary", ()), id="claude-effort"),
        pytest.param("codex", "gpt-6.1-sol(xhigh)[1m]", {}, None, None, id="codex-gpt-effort-context"),
        pytest.param("grok", "grok-4", {}, "model not allowed in this harness", ("grok-4", "primary", ()), id="grok-uninstalled"),
        pytest.param("grok", "grok-4", {"grok_models": ("grok-4", "grok-4-fast")}, None, None, id="grok-installed"),
        pytest.param("grok", "grok-4-fast", {"grok_models": ("grok-4", "grok-4-fast")}, None, None, id="grok-installed-second"),
        pytest.param("grok", "grok-4-fast", {"grok_models": ("grok-4",)}, "model not allowed in this harness", ("grok-4-fast", "primary", ()), id="grok-exact-match"),
        pytest.param("grok", "Grok-4", {"grok_models": ("grok-4",)}, "model not allowed in this harness", ("Grok-4", "primary", ()), id="grok-case-sensitive"),
        pytest.param("grok", "gpt-6.3-astra", {"grok_models": ("gpt-6.3-astra",)}, "model not allowed in this harness", ("gpt-6.3-astra", "primary", ("claude", "codex")), id="grok-no-gpt"),
        pytest.param("grok", "claude-opus-5-5", {"grok_models": ("claude-opus-5-5",)}, "model not allowed in this harness", ("claude-opus-5-5", "primary", ("claude",)), id="grok-no-claude"),
        pytest.param("grok", "gemini-4-neon-high", {"grok_models": ("gemini-4-neon-high",)}, "model not allowed in this harness", ("gemini-4-neon-high", "primary", ("agy",)), id="grok-no-agy"),
        pytest.param("claude", "claude-opus-5-5", {"parent": "codex"}, None, None, id="codex-parent-claude-child"),
        pytest.param("claude", "gpt-6.3-astra", {"parent": "codex"}, "cross-harness child", None, id="codex-parent-gpt-child"),
        pytest.param("codex", "gpt-6.3-astra", {"parent": "claude"}, "cross-harness child", None, id="claude-parent-codex-child"),
        pytest.param("codex", "gpt-6.3-astra", {"fallback": "claude-opus-5-5"}, "invalid fallback", ("claude-opus-5-5", "fallback", ("claude",)), id="codex-claude-fallback"),
        pytest.param("claude", "gpt-6.3-astra", {"fallback": "claude-haiku-5-5"}, None, None, id="claude-haiku-fallback"),
        pytest.param("agy", "gemini-4-neon-high", {"role": "security-reviewer", "routing": AIMODEL}, None, None, id="agy-role-assigned-model"),
        pytest.param("codex", "claude-opus-5-5", {}, GPT_ERROR, ("claude-opus-5-5", "primary", ("claude",)), id="codex-claude"),
        pytest.param("agy", "claude-opus-5-5", {}, "unknown agy model", ("claude-opus-5-5", "primary", ("claude",)), id="agy-claude"),
        pytest.param("claude", "grok-4", {}, "model not allowed in this harness", ("grok-4", "primary", ()), id="claude-grok"),
        pytest.param("claude", "opus", {}, None, None, id="claude-alias"),
        pytest.param("claude", "sonnet[1m]", {}, None, None, id="claude-alias-context"),
        pytest.param("claude", "fable", {}, None, None, id="claude-fable"),
        pytest.param("claude", "fable[1m]", {}, None, None, id="claude-fable-context"),
        pytest.param("claude", "fable", {"routing": AIMODEL}, f"{GPT_ERROR} ([routing] families)", ("fable", "primary", ("claude",)), id="aimodel-fable"),
        pytest.param("claude", "fable[1m]", {"routing": AIMODEL}, f"{GPT_ERROR} ([routing] families)", ("fable[1m]", "primary", ("claude",)), id="aimodel-fable-context"),
        pytest.param("claude", "claude-opus-5-5", {"routing": AIMODEL}, f"{GPT_ERROR} ([routing] families)", ("claude-opus-5-5", "primary", ("claude",)), id="aimodel-claude"),
        pytest.param("claude", "gpt-6.3-astra", {"fallback": "claude-haiku-5-5", "routing": AIMODEL}, "invalid fallback ([routing] fallback_families)", ("claude-haiku-5-5", "fallback", ("claude",)), id="aimodel-claude-fallback"),
        pytest.param("agy", "gemini-helium-high", {"role": "security-reviewer", "routing": AIMODEL}, "unexpected primary for Neon seat ([routing] agy_role_model)", ("gemini-helium-high", "primary", ("agy",)), id="agy-role-wrong-model"),
        pytest.param("claude", "gpt-6.3-astra", {"routing": {"families": ["gpt", "gemini"]}}, "[routing] families: unknown family 'gemini'", None, id="unknown-family"),
        pytest.param("claude", "gpt-6.3-astra", {"fallback": "claude-haiku-5-5", "routing": {"families": ["gpt", "claude"]}}, None, None, id="default-fallback-allowed"),
        pytest.param("claude", "gpt-6.3-astra", {"fallback": "claude-haiku-5-5", "routing": {"families": ["gpt"]}}, "invalid fallback ([routing] families)", ("claude-haiku-5-5", "fallback", ("claude",)), id="default-fallback-refused"),
        pytest.param("claude", None, {}, "missing model", (None, "primary", ()), id="claude-missing-model"),
    ],
)
def test_route(harness, model, options, reason, fields):
    with nullcontext() if reason is None else pytest.raises(ValueError, match=re.escape(reason)) as caught:
        assert route(harness, model, **options) is None
    if fields is not None:
        assert isinstance(caught.value, ModelRefused)
        assert (caught.value.model, caught.value.source, caught.value.harnesses) == fields

# codechi:test zut
import re
from contextlib import nullcontext

import pytest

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
HARNESSES = [("claude", "--model"), ("codex", "-m")]
GPT_ERROR = "only an explicit approved GPT model is allowed"


@pytest.mark.parametrize(
    "harness,model,options,reason",
    [
        pytest.param(h, "gpt-6.3-astra", {"fallback": m, "routing": AIMODEL}, "invalid fallback", id=f"{h}-fallback-{m}")
        for h, _ in HARNESSES for m in BAD_MODELS
    ] + [
        pytest.param("agy", m, {"parent": "agy", "routing": AIMODEL}, None, id=f"agy-parent-{m}")
        for m in AGY_MODELS
    ] + [
        pytest.param("agy", "gpt-6.3-astra", {"routing": AIMODEL}, "unknown agy model", id="agy-gpt"),
        pytest.param("agy", "gemini-4-neon-high", {"fallback": "gpt-6.3-astra", "routing": AIMODEL}, "agy cannot fall back", id="agy-fallback"),
        pytest.param("claude", "claude-opus-5-5", {}, None, id="claude-opus"),
        pytest.param("claude", "claude-opus-5-5[1m]", {}, None, id="claude-opus-context"),
        pytest.param("claude", "gpt-6.1-sol-high", {}, "model not allowed in this harness", id="claude-gpt-suffix"),
        pytest.param("claude", "claude-opus-5-5(high)", {}, "model not allowed in this harness", id="claude-effort"),
        pytest.param("codex", "gpt-6.1-sol(xhigh)[1m]", {}, None, id="codex-gpt-effort-context"),
        pytest.param("grok", "grok-4", {}, "unrecognized harness", id="grok-grok"),
        pytest.param("claude", "gpt-6.3-astra", {"fallback": "claude-haiku-5-5"}, None, id="claude-haiku-fallback"),
        pytest.param("agy", "gemini-4-neon-high", {"role": "security-reviewer", "routing": AIMODEL}, None, id="agy-role-assigned-model"),
        pytest.param("codex", "claude-opus-5-5", {}, GPT_ERROR, id="codex-claude"),
        pytest.param("agy", "claude-opus-5-5", {}, "unknown agy model", id="agy-claude"),
        pytest.param("claude", "grok-4", {}, "model not allowed in this harness", id="claude-grok"),
        pytest.param("claude", "opus", {}, None, id="claude-alias"),
        pytest.param("claude", "sonnet[1m]", {}, None, id="claude-alias-context"),
        pytest.param("claude", "fable", {}, None, id="claude-fable"),
        pytest.param("claude", "fable[1m]", {}, None, id="claude-fable-context"),
        pytest.param("claude", "fable", {"routing": AIMODEL}, f"{GPT_ERROR} ([routing] families)", id="aimodel-fable"),
        pytest.param("claude", "fable[1m]", {"routing": AIMODEL}, f"{GPT_ERROR} ([routing] families)", id="aimodel-fable-context"),
        pytest.param("claude", "claude-opus-5-5", {"routing": AIMODEL}, f"{GPT_ERROR} ([routing] families)", id="aimodel-claude"),
        pytest.param("claude", "gpt-6.3-astra", {"fallback": "claude-haiku-5-5", "routing": AIMODEL}, "invalid fallback ([routing] fallback_families)", id="aimodel-claude-fallback"),
        pytest.param("agy", "gemini-helium-high", {"role": "security-reviewer", "routing": AIMODEL}, "unexpected primary for Neon seat ([routing] agy_role_model)", id="agy-role-wrong-model"),
        pytest.param("claude", "gpt-6.3-astra", {"routing": {"families": ["gpt", "gemini"]}}, "[routing] families: unknown family 'gemini'", id="unknown-family"),
        pytest.param("claude", "gpt-6.3-astra", {"fallback": "claude-haiku-5-5", "routing": {"families": ["gpt", "claude"]}}, None, id="default-fallback-allowed"),
        pytest.param("claude", "gpt-6.3-astra", {"fallback": "claude-haiku-5-5", "routing": {"families": ["gpt"]}}, "invalid fallback ([routing] families)", id="default-fallback-refused"),
    ],
)
def test_route(harness, model, options, reason):
    with nullcontext() if reason is None else pytest.raises(ValueError, match=re.escape(reason)):
        assert route(harness, model, **options) is None

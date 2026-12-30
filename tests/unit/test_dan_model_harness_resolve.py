# codechi:test zut
import re

import pytest

from dan.model.harness import Harness, Setting, Selection, BrokenRule, family_of, resolve, fallback, delegate

C, X, A, G = Harness.CLAUDE_CODE, Harness.CODEX, Harness.AGY, Harness.GROK
ALL = {C, X, A, G}


@pytest.mark.parametrize("model,expected", [
    pytest.param("gpt-6.1-sol", "openai", id="openai"),
    pytest.param("GPT-6-luna(high)", "openai", id="openai-case-effort"),
    pytest.param("neon", "neon", id="neon"),
    pytest.param("neon-2(xhigh)", "neon", id="neon-effort"),
    pytest.param("helium-1", "helium", id="helium"),
    pytest.param("grok-4", "grok", id="grok"),
    pytest.param("GROK-4(high)", "grok", id="grok-case-effort"),
    pytest.param("claude-opus-5-5", "anthropic", id="claude"),
    pytest.param("opus", "anthropic", id="opus"),
    pytest.param("fable(max)", "anthropic", id="fable-effort"),
    pytest.param("mystery-1", None, id="unknown"),
])
def test_family_of(model, expected):
    assert family_of(model) == expected


@pytest.mark.parametrize("settings,narrow,available,rule,harness,model,cli", [
    pytest.param([Setting("seat", C, "gpt-6.1-sol")], {}, ALL, None, C, "gpt-6.1-sol", None, id="openai-claude"),
    pytest.param([Setting("seat", X, "gpt-6.1-sol")], {}, ALL, None, X, "gpt-6.1-sol", None, id="openai-codex"),
    pytest.param([Setting("seat", A, "gpt-6.1-sol")], {}, ALL, "route", A, "gpt-6.1-sol", None, id="openai-agy"),
    pytest.param([Setting("seat", A, "gpt-6.1-sol")], {"openai": {A, C}}, ALL, "route", A, "gpt-6.1-sol", None, id="openai-cannot-widen"),
    pytest.param([Setting("seat", X, "gpt-6.1-sol")], {"openai": {C}}, ALL, "manifest-narrow", X, "gpt-6.1-sol", None, id="openai-narrow"),
    pytest.param([Setting("seat", A, "neon")], {}, ALL, None, A, "neon", None, id="neon-agy"),
    pytest.param([Setting("seat", A, "helium")], {}, ALL, None, A, "helium", None, id="helium-agy"),
    pytest.param([Setting("seat", C, "neon")], {}, ALL, "route", C, "neon", None, id="neon-claude"),
    pytest.param([Setting("seat", C, "helium")], {}, ALL, "route", C, "helium", None, id="helium-claude"),
    pytest.param([Setting("seat", X, "helium")], {}, ALL, "route", X, "helium", None, id="helium-codex"),
    pytest.param([Setting("seat", G, "grok-4")], {}, ALL, None, G, "grok-4", None, id="grok-native"),
    pytest.param([Setting("seat", C, "grok-4")], {"other": ALL, "grok": ALL}, ALL, "route", C, "grok-4", None, id="grok-claude-widened"),
    pytest.param([Setting("seat", X, "grok-4")], {"other": ALL, "grok": ALL}, ALL, "route", X, "grok-4", None, id="grok-codex-widened"),
    pytest.param([Setting("seat", A, "grok-4")], {"other": ALL, "grok": ALL}, ALL, "route", A, "grok-4", None, id="grok-agy-widened"),
    pytest.param([Setting("seat", G, "grok-4")], {}, {C, X, A}, "harness-unavailable", G, "grok-4", "grok", id="grok-native-unavailable"),
    pytest.param([Setting("seat", model="claude-opus-5-5")], {}, ALL, None, C, "claude-opus-5-5", None, id="claude-default"),
    pytest.param([Setting("seat", X, "claude-opus-5-5")], {"other": ALL, "anthropic": ALL}, ALL, "route", X, "claude-opus-5-5", None, id="claude-codex-widened"),
    pytest.param([Setting("seat", A, "claude-opus-5-5")], {"other": ALL, "anthropic": ALL}, ALL, "route", A, "claude-opus-5-5", None, id="claude-agy-widened"),
    pytest.param([Setting("seat", G, "claude-opus-5-5")], {"other": ALL, "anthropic": ALL}, ALL, "route", G, "claude-opus-5-5", None, id="claude-grok-widened"),
    pytest.param([Setting("seat", C, "opus"), Setting("/model", X, "opus")], {}, ALL, "route", X, "opus", None, id="claude-override-codex"),
    pytest.param([Setting("seat", X, "gpt-6.1-sol"), Setting("retry", model="sonnet")], {"other": ALL, "anthropic": ALL}, ALL, "route", X, "sonnet", None, id="claude-retry-codex"),
    pytest.param([Setting("seat", C, "opus")], {"anthropic": {X}}, ALL, "manifest-narrow", C, "opus", None, id="claude-narrow"),
    pytest.param([Setting("seat", G, "mystery-1")], {"other": {C, G}}, ALL, None, G, "mystery-1", None, id="other-widened"),
    pytest.param([Setting("seat", G, "mystery-1")], {"other": {C}}, ALL, "manifest-narrow", G, "mystery-1", None, id="other-narrow"),
    pytest.param([Setting("seat", model="neon")], {}, ALL, "route", C, "neon", None, id="neon-default"),
    pytest.param([Setting("seat", A, "neon")], {}, {C}, "harness-unavailable", A, "neon", "agy", id="agy-unavailable"),
    pytest.param([Setting("seat", C, "opus")], {}, {X}, "harness-unavailable", C, "opus", "claude", id="claude-unavailable"),
    pytest.param([Setting("seat", X, "gpt-6.1-sol")], {}, {C}, "harness-unavailable", X, "gpt-6.1-sol", "codex", id="codex-unavailable"),
    pytest.param([Setting("seat", G, "mystery-1")], {"other": {G}}, {C}, "harness-unavailable", G, "mystery-1", "grok", id="grok-unavailable"),
    pytest.param([Setting("seat", C, "opus"), Setting("CLAUDE_CODE_SUBAGENT_MODEL", model="sonnet")], {}, ALL, None, C, "sonnet", None, id="subagent-override"),
    pytest.param([Setting("seat", C, "opus"), Setting("CLAUDE_CODE_SUBAGENT_MODEL", model="sonnet"), Setting("/model", model="fable")], {}, ALL, None, C, "fable", None, id="model-switch"),
    pytest.param([Setting("seat", G, "mystery-1"), Setting("docs", model="mystery-2")], {"other": {C, G}}, ALL, None, G, "mystery-2", None, id="model-keeps-harness"),
    pytest.param([Setting("seat", C, "neon"), Setting("docs", model="opus")], {}, ALL, None, C, "opus", None, id="only-final-valid"),
    pytest.param([Setting("seat", C, "opus"), Setting("retry", model="neon")], {}, ALL, "route", C, "neon", None, id="only-final-invalid"),
])
def test_resolve(settings, narrow, available, rule, harness, model, cli):
    result = resolve(settings, narrow, available)
    if rule is None:
        assert isinstance(result, Selection)
        assert (result.harness, result.model, result.peer) == (harness, model, False)
    else:
        assert isinstance(result, BrokenRule)
        assert (result.rule, result.harness, result.model) == (rule, harness, model)
        if cli is not None:
            assert re.search(rf"\b{re.escape(cli)}\b", result.reason)
            if cli == "claude":
                assert "claude_code" not in result.reason


@pytest.mark.parametrize("selection,narrow,available,rule,harness,model", [
    pytest.param(Selection(C, "gpt-6.1-sol"), {}, ALL, None, X, "gpt-6.1-sol", id="openai-to-codex"),
    pytest.param(Selection(C, "opus"), {"other": ALL, "anthropic": ALL}, ALL, "no-allowed-harness", None, "opus", id="claude-no-alternative-widened"),
    pytest.param(Selection(C, "opus"), {}, ALL, "no-allowed-harness", None, "opus", id="claude-no-alternative"),
    pytest.param(Selection(C, "mystery-1"), {"other": {C, G}}, ALL, None, G, "mystery-1", id="other-narrow-to-grok"),
    pytest.param(Selection(A, "neon"), {}, ALL, "no-allowed-harness", None, "neon", id="neon-no-alternative"),
    pytest.param(Selection(G, "grok-4"), {"other": ALL, "grok": ALL}, ALL, "no-allowed-harness", None, "grok-4", id="grok-no-alternative-widened"),
    pytest.param(Selection(C, "gpt-6.1-sol"), {}, {C, A}, "no-allowed-harness", None, "gpt-6.1-sol", id="openai-no-available-alternative"),
])
def test_fallback(selection, narrow, available, rule, harness, model):
    result = fallback(selection, narrow, available)
    if rule is None:
        assert isinstance(result, Selection)
        assert (result.harness, result.model, result.peer) == (harness, model, False)
    else:
        assert isinstance(result, BrokenRule)
        assert (result.rule, result.harness, result.model) == (rule, harness, model)


@pytest.mark.parametrize("parent,helper,narrow,available,rule,harness,model,peer", [
    pytest.param(Selection(A, "neon"), [Setting("helper", model="helium")], {}, ALL, None, A, "helium", False, id="neon-to-helium"),
    pytest.param(Selection(A, "neon"), [Setting("helper", model="gpt-6.1-sol")], {}, ALL, "neon-delegation", None, "gpt-6.1-sol", None, id="neon-to-openai"),
    pytest.param(Selection(A, "neon"), [Setting("helper", model="claude-opus-5-5")], {}, ALL, "neon-delegation", None, "claude-opus-5-5", None, id="neon-to-claude"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="sonnet")], {}, ALL, None, C, "sonnet", False, id="same-vendor-claude"),
    pytest.param(Selection(X, "gpt-6.1-sol"), [Setting("helper", model="sonnet")], {}, ALL, None, C, "sonnet", True, id="codex-claude-peer"),
    pytest.param(Selection(C, "opus"), [Setting("helper", X, "gpt-6.1-sol")], {}, ALL, None, X, "gpt-6.1-sol", True, id="peer-explicit-codex"),
    pytest.param(Selection(G, "mystery-1"), [Setting("helper", model="gpt-6.1-sol")], {}, ALL, None, C, "gpt-6.1-sol", True, id="peer-default-claude"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="grok-4")], {}, ALL, None, G, "grok-4", True, id="peer-grok-native"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="neon")], {}, ALL, None, A, "neon", True, id="peer-neon-native"),
    pytest.param(Selection(X, "gpt-6.1-sol"), [Setting("helper", model="helium")], {}, ALL, None, A, "helium", True, id="peer-helium-native"),
    pytest.param(Selection(C, "opus"), [Setting("helper", C, "grok-4")], {}, ALL, "route", C, "grok-4", None, id="peer-grok-explicit-conflict"),
    pytest.param(Selection(C, "opus"), [Setting("helper", X, "neon")], {}, ALL, "route", X, "neon", None, id="peer-neon-explicit-conflict"),
    pytest.param(Selection(C, "opus"), [Setting("helper", C, "helium")], {}, ALL, "route", C, "helium", None, id="peer-helium-explicit-conflict"),
    pytest.param(Selection(C, "opus"), [Setting("earlier", X), Setting("helper", model="grok-4")], {}, ALL, "route", X, "grok-4", None, id="peer-grok-earlier-conflict"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="grok-4")], {}, {C, X, A}, "harness-unavailable", G, "grok-4", None, id="peer-grok-unavailable"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="neon")], {}, {C, X, G}, "harness-unavailable", A, "neon", None, id="peer-neon-unavailable"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="helium")], {}, {C, X, G}, "harness-unavailable", A, "helium", None, id="peer-helium-unavailable"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="grok-4")], {"grok": {C}}, ALL, "manifest-narrow", G, "grok-4", None, id="peer-grok-narrowed"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="neon")], {"neon": {C}}, ALL, "manifest-narrow", A, "neon", None, id="peer-neon-narrowed"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="helium")], {"helium": {C}}, ALL, "manifest-narrow", A, "helium", None, id="peer-helium-narrowed"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="mystery-1")], {}, ALL, None, C, "mystery-1", True, id="unknown-vendor-is-peer"),
    pytest.param(Selection(G, "mystery-1"), [Setting("helper")], {}, ALL, None, G, "mystery-1", False, id="unknown-inherits-parent-model"),
    pytest.param(Selection(G, "mystery-1"), [Setting("helper", model="mystery-1")], {}, ALL, None, G, "mystery-1", False, id="unknown-same-model-subagent"),
    pytest.param(Selection(C, "opus"), [Setting("helper", X, "sonnet")], {}, ALL, "route", X, "sonnet", None, id="claude-explicit-codex-refused"),
])
def test_delegate(parent, helper, narrow, available, rule, harness, model, peer):
    result = delegate(parent, helper, {"other": ALL, "anthropic": ALL, **narrow}, available)
    if rule is None:
        assert isinstance(result, Selection)
        assert (result.harness, result.model, result.peer) == (harness, model, peer)
    else:
        assert isinstance(result, BrokenRule)
        assert (result.rule, result.harness, result.model) == (rule, harness, model)

# codechi:test zut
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
    pytest.param("claude-opus-5-5", "anthropic", id="claude"),
    pytest.param("opus", "anthropic", id="opus"),
    pytest.param("fable(max)", "anthropic", id="fable-effort"),
    pytest.param("grok-4", None, id="grok-unknown"),
])
def test_family_of(model, expected):
    assert family_of(model) == expected


@pytest.mark.parametrize("settings,narrow,available,rule,harness,model", [
    pytest.param([Setting("seat", C, "gpt-6.1-sol")], {}, ALL, None, C, "gpt-6.1-sol", id="openai-claude"),
    pytest.param([Setting("seat", A, "gpt-6.1-sol")], {}, ALL, "route", A, "gpt-6.1-sol", id="openai-agy"),
    pytest.param([Setting("seat", A, "neon")], {}, ALL, None, A, "neon", id="neon-agy"),
    pytest.param([Setting("seat", A, "helium")], {}, ALL, None, A, "helium", id="helium-agy"),
    pytest.param([Setting("seat", C, "neon")], {}, ALL, "route", C, "neon", id="neon-claude"),
    pytest.param([Setting("seat", C, "helium")], {}, ALL, "route", C, "helium", id="helium-claude"),
    pytest.param([Setting("seat", C, "opus"), Setting("/model", X, "opus")], {}, ALL, "manifest-narrow", X, "opus", id="other-codex-no-list-refused"),
    pytest.param([Setting("seat", A, "claude-opus-5-5")], {}, ALL, "manifest-narrow", A, "claude-opus-5-5", id="other-agy-no-list-refused"),
    pytest.param([Setting("seat", G, "grok-4")], {}, ALL, "manifest-narrow", G, "grok-4", id="unknown-grok-no-list-refused"),
    pytest.param([Setting("seat", X, "helium")], {}, ALL, "route", X, "helium", id="helium-codex"),
    pytest.param([Setting("seat", X, "claude-opus-5-5")], {"other": {X}}, ALL, None, X, "claude-opus-5-5", id="other-narrow-codex"),
    pytest.param([Setting("seat", model="claude-opus-5-5")], {}, ALL, None, C, "claude-opus-5-5", id="other-default"),
    pytest.param([Setting("seat", model="neon")], {}, ALL, "route", C, "neon", id="neon-default"),
    pytest.param([Setting("seat", G, "claude-opus-5-5")], {"other": {C}}, ALL, "manifest-narrow", G, "claude-opus-5-5", id="manifest-narrows"),
    pytest.param([Setting("seat", A, "gpt-6.1-sol")], {"openai": {A, C}}, ALL, "route", A, "gpt-6.1-sol", id="manifest-cannot-widen"),
    pytest.param([Setting("seat", A, "neon")], {}, {C}, "harness-unavailable", A, "neon", id="unavailable-no-substitute"),
    pytest.param([Setting("seat", C, "opus"), Setting("CLAUDE_CODE_SUBAGENT_MODEL", model="sonnet")], {}, ALL, None, C, "sonnet", id="subagent-override"),
    pytest.param([Setting("seat", C, "opus"), Setting("CLAUDE_CODE_SUBAGENT_MODEL", model="sonnet"), Setting("/model", model="fable")], {}, ALL, None, C, "fable", id="model-switch"),
    pytest.param([Setting("seat", G, "opus"), Setting("docs", model="sonnet")], {"other": {C, G}}, ALL, None, G, "sonnet", id="model-keeps-harness"),
    pytest.param([Setting("seat", C, "neon"), Setting("docs", model="opus")], {}, ALL, None, C, "opus", id="only-final-valid"),
    pytest.param([Setting("seat", C, "opus"), Setting("retry", model="neon")], {}, ALL, "route", C, "neon", id="only-final-invalid"),
])
def test_resolve(settings, narrow, available, rule, harness, model):
    result = resolve(settings, narrow, available)
    if rule is None:
        assert isinstance(result, Selection)
        assert (result.harness, result.model, result.peer) == (harness, model, False)
    else:
        assert isinstance(result, BrokenRule)
        assert (result.rule, result.harness, result.model) == (rule, harness, model)


@pytest.mark.parametrize("settings,narrow,reason", [
    pytest.param([Setting("seat", X, "fable")], {},
                 "Default narrow excludes codex for fable", id="default-narrow"),
    pytest.param([Setting("seat", G, "claude-opus-5-5")], {"other": {C}},
                 "Manifest excludes grok for claude-opus-5-5", id="manifest-narrow"),
    pytest.param([Setting("seat", X, "fable")], {"openai": {C}},
                 "Default narrow excludes codex for fable", id="manifest-other-family"),
])
def test_resolve_narrow_reason(settings, narrow, reason):
    result = resolve(settings, narrow, ALL)
    assert isinstance(result, BrokenRule)
    assert result.rule == "manifest-narrow"
    assert result.reason == reason


@pytest.mark.parametrize("selection,narrow,available,rule,harness,model", [
    pytest.param(Selection(C, "gpt-6.1-sol"), {}, ALL, None, X, "gpt-6.1-sol", id="openai-to-codex"),
    pytest.param(Selection(C, "opus"), {"other": {C, G}}, ALL, None, G, "opus", id="other-narrow-to-grok"),
    pytest.param(Selection(C, "opus"), {}, ALL, "no-allowed-harness", None, "opus", id="other-no-manifest-stays"),
    pytest.param(Selection(A, "neon"), {}, ALL, "no-allowed-harness", None, "neon", id="neon-no-alternative"),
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


@pytest.mark.parametrize("parent,helper,rule,harness,model,peer", [
    pytest.param(Selection(A, "neon"), [Setting("helper", model="helium")], None, A, "helium", False, id="neon-to-helium"),
    pytest.param(Selection(A, "neon"), [Setting("helper", model="gpt-6.1-sol")], "neon-delegation", None, None, None, id="neon-to-openai"),
    pytest.param(Selection(A, "neon"), [Setting("helper", model="claude-opus-5-5")], "neon-delegation", None, None, None, id="neon-to-claude"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="sonnet")], None, C, "sonnet", False, id="same-vendor-claude"),
    pytest.param(Selection(G, "opus"), [Setting("helper", model="sonnet")], None, G, "sonnet", False, id="same-vendor-inherits-grok"),
    pytest.param(Selection(C, "opus"), [Setting("helper", X, "gpt-6.1-sol")], None, X, "gpt-6.1-sol", True, id="peer-explicit-codex"),
    pytest.param(Selection(G, "opus"), [Setting("helper", model="gpt-6.1-sol")], None, C, "gpt-6.1-sol", True, id="peer-default-claude"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="neon")], "route", C, "neon", None, id="peer-neon-default-refused"),
    pytest.param(Selection(C, "opus"), [Setting("helper", model="grok-4")], None, C, "grok-4", True, id="unknown-vendor-is-peer"),
    pytest.param(Selection(G, "grok-4"), [Setting("helper")], None, G, "grok-4", False, id="unknown-inherits-parent-model"),
    pytest.param(Selection(G, "grok-4"), [Setting("helper", model="grok-4")], None, G, "grok-4", False, id="unknown-same-model-subagent"),
    pytest.param(Selection(C, "opus"), [Setting("helper", X, "sonnet")], None, X, "sonnet", True, id="same-vendor-other-harness-is-peer"),
])
def test_delegate(parent, helper, rule, harness, model, peer):
    result = delegate(parent, helper, {"other": ALL}, ALL)
    if rule is None:
        assert isinstance(result, Selection)
        assert (result.harness, result.model, result.peer) == (harness, model, peer)
    else:
        assert isinstance(result, BrokenRule)
        assert result.rule == rule
        if rule == "route":
            assert (result.harness, result.model) == (harness, model)

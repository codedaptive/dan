# codechi:test zut
import pytest

from dan.model.check_launch import check_launch
from dan.model.model_refused import ModelRefused
from test_dan_model_route import AIMODEL


@pytest.mark.parametrize("options,text,refused_model,source", [
    pytest.param(
        {"env": {"CLAUDE_CODE_SUBAGENT_MODEL": "unknown"}},
        "Display-Seat: refused model unknown from CLAUDE_CODE_SUBAGENT_MODEL: model not allowed in this harness; no family matches the model",
        "unknown", "CLAUDE_CODE_SUBAGENT_MODEL", id="argv-model-env-refused",
    ),
    pytest.param(
        {"argv": ["--model", "claude-opus-5-5", "--settings", '{"model":"unknown"}'], "settings": {}},
        "Display-Seat: refused model unknown from --settings (model): model not allowed in this harness; no family matches the model",
        "unknown", "--settings (model)", id="inline-settings",
    ),
    pytest.param(
        {"argv": [], "settings_files": [("work/.claude/settings.json", {"model": "gemini-helium-high"})]},
        "Display-Seat: refused model gemini-helium-high from work/.claude/settings.json (model): model not allowed in this harness; allowed harnesses: agy",
        "gemini-helium-high", "work/.claude/settings.json (model)", id="no-model-settings-file",
    ),
    pytest.param({"argv": []}, "Display-Seat: refused --model: one explicit model required",
        None, "--model", id="missing-model"),
    pytest.param({"argv": [], "env": {"CODETEAM_MODEL": ""}},
        "Display-Seat: refused --model: one explicit model required", None, "--model", id="no-flag-empty-env"),
    pytest.param({"argv": ["--model", "claude-opus-5-5"], "env": {"CODETEAM_MODEL": ""}, "settings_files": [("work/.claude/settings.json", {"model": "  "})]},
        None, None, None, id="allowed-flag-empty-values"),
    pytest.param({"argv": ["--model", ""]},
        "Display-Seat: refused --model: missing model", None, "--model", id="argv-blank-model"),
    pytest.param({"argv": ["--model", "claude-opus-5-5", "--model", " "]},
        "Display-Seat: refused --model (second): missing model", None, "--model (second)", id="argv-blank-second"),
    pytest.param({"argv": ["--model", "claude-opus-5-5", "--fallback-model", ""]},
        "Display-Seat: refused --fallback-model: missing model", None, "--fallback-model", id="argv-blank-fallback"),
    pytest.param({"argv": ["--model", "unknown"]},
        "Display-Seat: refused model unknown from --model: model not allowed in this harness; no family matches the model", "unknown", "--model", id="flag-unknown"),
    pytest.param({"argv": ["--model", "gpt-6.2-sol"]},
        "Display-Seat: refused model gpt-6.2-sol from --model: model not allowed in this harness; no family matches the model", "gpt-6.2-sol", "--model", id="flag-gpt-6.2-sol"),
    pytest.param({"argv": ["--model", "gpt-6.1-sol(neon)"]},
        "Display-Seat: refused model gpt-6.1-sol(neon) from --model: model not allowed in this harness; no family matches the model", "gpt-6.1-sol(neon)", "--model", id="flag-gpt-6.1-sol-neon"),
    pytest.param({"argv": ["--model", "gemini-helium-high"]},
        "Display-Seat: refused model gemini-helium-high from --model: model not allowed in this harness; allowed harnesses: agy", "gemini-helium-high", "--model", id="flag-agy"),
    pytest.param({"argv": ["--model", "gemini-helium-high"], "env": {"CODETEAM_MODEL": "gemini-helium-high"}},
        "Display-Seat: refused model gemini-helium-high from --model: model not allowed in this harness; allowed harnesses: agy",
        "gemini-helium-high", "--model", id="codeteam-model-copy"),
    pytest.param({"argv": ["--model", "claude-opus-5-5"], "env": {"CODETEAM_MODEL": "gemini-helium-high"}},
        "Display-Seat: refused model gemini-helium-high from CODETEAM_MODEL: model not allowed in this harness; allowed harnesses: agy",
        "gemini-helium-high", "CODETEAM_MODEL", id="allowed-flag-env-refused"),
    pytest.param({"argv": [], "env": {"CLAUDE_CODE_SUBAGENT_MODEL": "claude-opus-5-5"}},
        "Display-Seat: refused --model: one explicit model required", None, "--model", id="allowed-model-in-env-no-flag"),
    pytest.param({"argv": [], "env": {"CLAUDE_CODE_SUBAGENT_MODEL": "unknown"}},
        "Display-Seat: refused model unknown from CLAUDE_CODE_SUBAGENT_MODEL: model not allowed in this harness; no family matches the model",
        "unknown", "CLAUDE_CODE_SUBAGENT_MODEL", id="no-flag-env-refused"),
    pytest.param({"argv": ["--model", "claude-opus-5-5", "--model", "claude-opus-5-5"]},
        "Display-Seat: refused --model (second): one explicit model required", None, "--model (second)", id="two-models"),
    pytest.param({"argv": ["--model", "claude-opus-5-5", "--model"]},
        "Display-Seat: refused --model (second): missing model", None, "--model (second)", id="second-model-bare"),
    pytest.param(
        {"env": {"CLAUDE_CODE_SUBAGENT_MODEL": "gemini-helium-high"}},
        "Display-Seat: refused model gemini-helium-high from CLAUDE_CODE_SUBAGENT_MODEL: model not allowed in this harness; allowed harnesses: agy",
        "gemini-helium-high", "CLAUDE_CODE_SUBAGENT_MODEL", id="env-subagent-model",
    ),
    pytest.param(
        {"env": {"ANTHROPIC_DEFAULT_OPUS_MODEL": "unknown"}},
        "Display-Seat: refused model unknown from ANTHROPIC_DEFAULT_OPUS_MODEL: model not allowed in this harness; no family matches the model",
        "unknown", "ANTHROPIC_DEFAULT_OPUS_MODEL", id="env-opus-model",
    ),
    pytest.param(
        {"env": {"ANTHROPIC_DEFAULT_OPUS_FALLBACK": "gemini-helium-high"}},
        "Display-Seat: refused model gemini-helium-high from ANTHROPIC_DEFAULT_OPUS_FALLBACK: model not allowed in this harness; allowed harnesses: agy",
        "gemini-helium-high", "ANTHROPIC_DEFAULT_OPUS_FALLBACK", id="env-fallback",
    ),
    pytest.param(
        {"argv": ["--model", "claude-opus-5-5"], "settings": {"model": "unknown"}},
        "Display-Seat: refused model unknown from --settings (model): model not allowed in this harness; no family matches the model",
        "unknown", "--settings (model)", id="settings-arg-on-passing-launch",
    ),
    pytest.param(
        {"argv": ["--model", "claude-opus-5-5", "--settings", '{"lane_class":{"x":{"model":"gemini-helium-high"}}}'],
         "settings": {"lane_class": {"x": {"model": "gemini-helium-high"}}}},
        "Display-Seat: refused model gemini-helium-high from --settings (model): model not allowed in this harness; allowed harnesses: agy",
        "gemini-helium-high", "--settings (model)", id="seat-settings",
    ),
    pytest.param(
        {"argv": ["--model", "claude-opus-5-5", "--agents", "x"]},
        "Display-Seat: refused --agents: unresolved override", None, "--agents", id="agents-override",
    ),
    pytest.param(
        {"argv": ["--model", "claude-opus-5-5", "-c", 'model="x"']},
        "Display-Seat: refused -c: ambiguous launch flag", None, "-c", id="ambiguous-c",
    ),
    pytest.param(
        {"argv": ["--model", "claude-opus-5-5", "--settings", '{"models":"x"}'], "settings": {"models": "x"}},
        "Display-Seat: refused --settings (models): unrecognized model list", None, "--settings (models)", id="inline-settings-structure",
    ),
    pytest.param(
        {"settings_files": [("work/.claude/settings.local.json", {"model": "gemini-helium-high"})]},
        "Display-Seat: refused model gemini-helium-high from work/.claude/settings.local.json (model): model not allowed in this harness; allowed harnesses: agy",
        "gemini-helium-high", "work/.claude/settings.local.json (model)", id="local-settings",
    ),
    pytest.param(
        {"settings_files": [("home/.claude/settings.json", {"env": {"ANTHROPIC_DEFAULT_OPUS_MODEL": "unknown"}})]},
        "Display-Seat: refused model unknown from home/.claude/settings.json (ANTHROPIC_DEFAULT_OPUS_MODEL): model not allowed in this harness; no family matches the model",
        "unknown", "home/.claude/settings.json (ANTHROPIC_DEFAULT_OPUS_MODEL)", id="home-settings-env",
    ),
    pytest.param(
        {"settings_files": [("work/.claude/settings.json", {"a": {"models": {"x": 1}}, "model": "gemini-helium-high"})]},
        "Display-Seat: refused work/.claude/settings.json (models): unrecognized model list",
        None, "work/.claude/settings.json (models)", id="nested-invalid-list",
    ),
    pytest.param({"settings_files": [("work/.claude/settings.json", ValueError("invalid JSON at line 1"))]},
        "Display-Seat: refused work/.claude/settings.json: invalid JSON at line 1", None, "work/.claude/settings.json", id="settings-unparsable"),
    pytest.param({"settings_files": [("work/.claude/settings.json", OSError("permission denied"))]},
        "Display-Seat: refused work/.claude/settings.json: permission denied", None, "work/.claude/settings.json", id="settings-read-error"),
    pytest.param(
        {"settings_files": [("work/.claude/settings.json", "x")]},
        "Display-Seat: refused work/.claude/settings.json: settings must be an object",
        None, "work/.claude/settings.json", id="settings-string-literal",
    ),
    pytest.param({"settings_files": [("work/.claude/settings.json", [])]},
        "Display-Seat: refused work/.claude/settings.json: settings must be an object", None, "work/.claude/settings.json", id="settings-not-object"),
    pytest.param(
        {"settings_files": [("first.json", {"model": "unknown"}), ("second.json", ValueError("invalid JSON"))]},
        "Display-Seat: refused model unknown from first.json (model): model not allowed in this harness; no family matches the model",
        "unknown", "first.json (model)", id="settings-file-order",
    ),
    pytest.param(
        {"role": "security-reviewer", "routing": AIMODEL, "argv": ["--model", "gpt-6.3-astra"]},
        "Display-Seat: refused model gpt-6.3-astra from --model: this role requires agy ([routing] agy_roles); allowed harnesses: claude, codex",
        "gpt-6.3-astra", "--model", id="agy-role",
    ),
    pytest.param({}, None, None, None, id="allowed-claude"),
    pytest.param(
        {"harness": "agy", "argv": ["--model", "gemini-helium-high"],
         "settings": {"model": "gemini-helium-high"}},
        None, None, None, id="agy-launch-and-settings",
    ),
    pytest.param(
        {"harness": "grok", "argv": ["--model", "xai-internal-7"], "grok_models": ["xai-internal-7"],
         "settings": {"model": "xai-internal-7"},
         "settings_files": [("grok.json", {"model": "xai-internal-7"})]},
        None, None, None, id="grok-installed-launch-and-settings",
    ),
    pytest.param(
        {"harness": "grok", "argv": ["--model", "xai-internal-7"], "grok_models": ["xai-internal-7"],
         "settings_files": [("grok.json", {"model": "xai-internal-8"})]},
        "Display-Seat: refused model xai-internal-8 from grok.json (model): model not allowed in this harness; no family matches the model",
        "xai-internal-8", "grok.json (model)", id="grok-uninstalled-settings-file",
    ),
    pytest.param(
        {"harness": "agy", "argv": ["--model", "gemini-helium-high", "--always-approve"]},
        "Display-Seat: refused --always-approve: bypass flag refused", None, "--always-approve", id="agy-bypass",
    ),
    pytest.param(
        {"harness": "grok", "argv": ["--model", "xai-internal-7", "--dangerously-skip-permissions"],
         "grok_models": ["xai-internal-7"]},
        "Display-Seat: refused --dangerously-skip-permissions: bypass flag refused",
        None, "--dangerously-skip-permissions", id="grok-bypass",
    ),
    pytest.param(
        {"harness": "claude", "parent": "codex", "argv": ["-p", "--model", "claude-opus-5-5"]},
        None, None, None, id="codex-claude-print-child",
    ),
    pytest.param(
        {"harness": "claude", "parent": "codex", "routing": {"families": ["claude"]},
         "argv": ["--print", "--model", "claude-opus-5-5"]},
        None, None, None, id="codex-claude-long-print-child-routing",
    ),
    pytest.param(
        {"harness": "codex", "parent": "codex", "argv": ["-m", "claude-opus-5-5"]},
        "Display-Seat: refused model claude-opus-5-5 from -m: only an explicit approved GPT model is allowed; allowed harnesses: claude",
        "claude-opus-5-5", "-m", id="codex-claude-model-refused",
    ),
    pytest.param(
        {"harness": "claude", "parent": "codex"},
        "Display-Seat: refused -p: a Claude child of a Codex seat runs as claude -p",
        None, "-p", id="codex-claude-child-missing-print",
    ),
    pytest.param(
        {"routing": AIMODEL, "argv": ["--model", "gpt-6.3-astra"]},
        None, None, None, id="allowed-gpt-routing",
    ),
])
def test_check_launch(options, text, refused_model, source):
    args = {"argv": ["--model", "claude-opus-5-5"], "env": {}, "settings": {}}
    args.update(options)
    if text is None:
        assert check_launch("Display-Seat", **args) is None
    else:
        with pytest.raises(ModelRefused) as caught:
            check_launch("Display-Seat", **args)
        assert str(caught.value) == text
        assert caught.value.model == refused_model
        assert caught.value.source == source

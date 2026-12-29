# codechi:test zut
import re
from contextlib import nullcontext
from pathlib import Path

import pytest

from dan.model.model_refused import ModelRefused
from dan.model.validate_launch import validate_launch
from test_dan_model_route import AIMODEL, BAD_MODEL_HARNESSES, BAD_MODELS, GPT_ERROR, HARNESSES


SNAPSHOT = "/tmp/dan-toy-seat-" + "a" * 64 + ".toml"


@pytest.mark.parametrize(
    "harness,argv,env,options,reason,fields",
    [
        pytest.param(h, [flag, "gpt-6.3-astra"], {}, {"routing": AIMODEL}, None, None, id=f"{h}-good")
        for h, flag in HARNESSES
    ] + [
        pytest.param(h, [flag, m], {}, {"routing": AIMODEL}, GPT_ERROR, (m, flag, BAD_MODEL_HARNESSES[m]), id=f"{h}-launch-{m}")
        for h, flag in HARNESSES for m in BAD_MODELS
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra", f"--fallback-model={m}"], {}, {"routing": AIMODEL}, GPT_ERROR, (m, "--fallback-model", BAD_MODEL_HARNESSES[m]), id=f"{h}-fallback-{m}")
        for h, flag in HARNESSES for m in BAD_MODELS
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra"], {"CLAUDE_CODE_SUBAGENT_MODEL": m}, {"routing": AIMODEL}, GPT_ERROR, (m, "CLAUDE_CODE_SUBAGENT_MODEL", BAD_MODEL_HARNESSES[m]), id=f"{h}-env-{m}")
        for h, flag in HARNESSES for m in BAD_MODELS
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra"], {}, {"parent": "agy", "routing": AIMODEL}, "cross-harness child", None, id=f"{h}-cross-harness")
        for h, flag in HARNESSES
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra"], {}, {"role": "security-reviewer", "routing": AIMODEL}, "this role requires agy ([routing] agy_roles)", ("gpt-6.3-astra", flag, ("claude", "codex")), id=f"{h}-agy-role")
        for h, flag in HARNESSES
    ] + [
        pytest.param(h, [], {}, {"routing": AIMODEL}, "one explicit model required", (None, "--model", ()), id=f"{h}-no-model")
        for h, _ in HARNESSES
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra", flag, "gpt-6.3-astra"], {}, {"routing": AIMODEL}, "one explicit model required", (None, f"{flag} (second)", ()), id=f"{h}-two-models")
        for h, flag in HARNESSES
    ] + [
        pytest.param("claude", ["--model", "gpt-6.3-astra", "--fallback-model", "claude-haiku-5-5"], {}, {"routing": {"families": ["gpt", "claude"], "fallback_families": ["gpt"]}}, "invalid fallback ([routing] fallback_families)", ("claude-haiku-5-5", "--fallback-model", ("claude",)), id="fallback-family-refused"),
        pytest.param("codex", ["-m", "gpt-6.3-astra", "-c", 'model="gemini-helium-high"'], {}, {"routing": AIMODEL}, "resolve Codex configuration before dispatch", (None, "-c", ()), id="codex-config"),
        pytest.param("claude", ["--model", "gemini-helium-high"], {"CODETEAM_MODEL": "unknown"}, {}, "model not allowed in this harness", ("gemini-helium-high", "--model", ("agy",)), id="claude-flag-before-env"),
        pytest.param("claude", [], {"CODETEAM_MODEL": ""}, {}, "one explicit model required", (None, "--model", ()), id="claude-no-model-empty-env"),
        pytest.param("claude", ["--model", ""], {}, {}, "missing model", (None, "--model", ()), id="claude-blank-model"),
        pytest.param("claude", ["--model", "claude-opus-5-5", "--agents", "x"], {}, {}, "unresolved override", (None, "--agents", ()), id="agents-override"),
        pytest.param("claude", ["--model", "claude-opus-5-5", "-c", 'model="x"'], {}, {}, "ambiguous launch flag", (None, "-c", ()), id="ambiguous-c"),
        pytest.param("claude", ["--model", "claude-opus-5-5", "--fallback-model", "claude-opus-5-5", "--fallback-model", "claude-opus-5-5"], {}, {}, "at most one fallback model allowed", (None, "--fallback-model", ()), id="two-fallbacks"),
        pytest.param("claude", ["--model", "claude-opus-5-5", "--settings", "settings.json"], {}, {}, "resolve settings files before dispatch", (None, "--settings", ()), id="settings-file"),
        pytest.param("claude", ["--model", "gpt-6.3-astra", "--settings", '{"model":"gemini-helium-high"}'], {}, {"routing": AIMODEL}, GPT_ERROR, ("gemini-helium-high", "--settings (model)", ("agy",)), id="claude-settings"),
        pytest.param("claude", ["--model", "claude-opus-5-5", "--model"], {}, {}, "missing model", (None, "--model (second)", ()), id="claude-second-bare"),
        pytest.param("claude", ["--model", "claude-opus-5-5"], {}, {}, None, None, id="claude-launch-opus"),
        pytest.param("claude", ["-p", "--model", "claude-opus-5-5"], {}, {"parent": "codex"}, None, None, id="codex-child-claude-print"),
        pytest.param("claude", ["--model", "claude-opus-5-5"], {}, {"parent": "codex"}, "claude -p", (None, "-p", ()), id="codex-child-missing-print"),
        pytest.param("codex", ["-m", "claude-opus-5-5"], {}, {}, GPT_ERROR, ("claude-opus-5-5", "-m", ("claude",)), id="codex-claude-primary"),
        pytest.param("codex", ["-m", "gpt-6.3-astra", "--fallback-model", "claude-opus-5-5"], {}, {}, GPT_ERROR, ("claude-opus-5-5", "--fallback-model", ("claude",)), id="codex-claude-fallback"),
        pytest.param("agy", [], {}, {}, "one explicit model required", (None, "--model", ()), id="agy-no-model"),
        pytest.param("grok", [], {}, {"grok_models": ("grok-4",)}, "one explicit model required", (None, "--model", ()), id="grok-no-model"),
        pytest.param("agy", ["--model", "gemini-4-neon-high", "--effort", "high"], {}, {}, None, None, id="agy-native"),
        pytest.param("agy", ["--model", "gemini-4-neon-high"], {"CODETEAM_MODEL": "gemini-4-neon-high"}, {}, None, None, id="agy-env-matching-model"),
        pytest.param("grok", ["-m", "grok-4", "--permission-mode", "default"], {}, {"grok_models": ("grok-4",)}, None, None, id="grok-native"),
        pytest.param("grok", ["-m", "grok-4", "--permission-mode", "default"], {"CODETEAM_MODEL": "grok-4"}, {"grok_models": ("grok-4",)}, None, None, id="grok-env-matching-model"),
        pytest.param("codex", ["-m", "gpt-6.3-astra"], {"CODETEAM_FALLBACK": "claude-opus-5-5"}, {}, GPT_ERROR, ("claude-opus-5-5", "CODETEAM_FALLBACK", ("claude",)), id="codex-env-claude-fallback"),
        pytest.param("claude", ["-p", "--model", "claude-opus-5-5", "--settings", '{"model":"gpt-6.3-astra"}'], {}, {"parent": "codex"}, "cross-harness child", ("gpt-6.3-astra", "--settings (model)", ("claude", "codex")), id="codex-child-gpt-inline-settings"),
        pytest.param("grok", ["-m", "grok-4-fast", "--permission-mode", "default"], {}, {"grok_models": ("grok-4",)}, "model not allowed in this harness", ("grok-4-fast", "-m", ()), id="grok-uninstalled-model"),
        *[pytest.param("agy", ["--model", "gemini-4-neon-high", flag], {}, {}, "bypass flag refused", (None, "--dangerously-skip-permissions", ()), id=f"agy-bypass-{flag}")
          for flag in ("--dangerously-skip-permissions", "--dangerously-skip-permissions=true")],
        *[pytest.param("grok", ["-m", "grok-4", *flags], {}, {"grok_models": ("grok-4",)}, "bypass flag refused", (None, flags[0].partition("=")[0], ()), id=f"grok-bypass-{index}")
          for index, flags in enumerate((("--always-approve",), ("--always-approve=true",),
                                         ("--permission-mode", "bypassPermissions"),
                                         ("--permission-mode=bypassPermissions",)))],
        pytest.param("claude", ["--model", "gpt-6.3-astra", "--settings", '{"model":"gpt-6.3-astra"}'], {}, {"routing": AIMODEL}, None, None, id="claude-valid-settings"),
        pytest.param("codex", ["-p", SNAPSHOT, "-m", "gpt-6.3-astra"], {}, {"routing": AIMODEL, "snapshot": SNAPSHOT}, None, None, id="checked-snapshot"),
        pytest.param("codex", ["-m", "gpt-6.3-astra", "-p", "/tmp/other.toml"], {}, {"routing": AIMODEL, "snapshot": SNAPSHOT}, "", (None, "-p", ()), id="different-snapshot"),
        pytest.param("codex", ["-m", "gpt-6.3-astra", "-p", SNAPSHOT], {}, {"routing": AIMODEL}, "", (None, "-p", ()), id="unchecked-snapshot"),
        pytest.param("codex", ["-m", "gpt-6.3-astra", "-p" + SNAPSHOT], {}, {"routing": AIMODEL, "snapshot": SNAPSHOT}, "", (None, "-p" + SNAPSHOT, ()), id="attached-profile"),
        pytest.param("codex", ["-m", "gpt-6.3-astra", "-p", SNAPSHOT], {}, {"routing": AIMODEL, "snapshot": Path(SNAPSHOT)}, "", (None, "-p", ()), id="non-string-snapshot"),
        pytest.param("codex", ["-m", "gpt-6.3-astra", "-p", SNAPSHOT, "-p", "/tmp/other.toml"], {}, {"routing": AIMODEL, "snapshot": SNAPSHOT}, "", (None, "-p", ()), id="second-profile"),
        *[pytest.param("codex", ["-m", "gpt-6.3-astra", flag, SNAPSHOT], {}, {"routing": AIMODEL, "snapshot": SNAPSHOT}, "", (None, flag, ()), id=f"snapshot-other-override-{flag}")
          for flag in ("--profile", "-c", "--config", "--oss", "--local-provider")],
    ],
)
def test_validate_launch(harness, argv, env, options, reason, fields):
    with nullcontext() if reason is None else pytest.raises(ValueError, match=re.escape(reason) if reason else None) as caught:
        assert validate_launch(harness, argv, env, **options) is None
    if fields is not None:
        assert isinstance(caught.value, ModelRefused)
        assert (caught.value.model, caught.value.source, caught.value.harnesses) == fields

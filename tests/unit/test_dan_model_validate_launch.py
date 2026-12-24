# codechi:test zut
import re
from contextlib import nullcontext

import pytest

from dan.model.validate_launch import validate_launch
from test_dan_model_route import AIMODEL, BAD_MODELS, GPT_ERROR, HARNESSES


@pytest.mark.parametrize(
    "harness,argv,env,options,reason",
    [
        pytest.param(h, [flag, "gpt-6.3-astra"], {}, {"routing": AIMODEL}, None, id=f"{h}-good")
        for h, flag in HARNESSES
    ] + [
        pytest.param(h, [flag, m], {}, {"routing": AIMODEL}, GPT_ERROR, id=f"{h}-launch-{m}")
        for h, flag in HARNESSES for m in BAD_MODELS
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra", f"--fallback-model={m}"], {}, {"routing": AIMODEL}, GPT_ERROR, id=f"{h}-fallback-{m}")
        for h, flag in HARNESSES for m in BAD_MODELS
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra"], {"CLAUDE_CODE_SUBAGENT_MODEL": m}, {"routing": AIMODEL}, GPT_ERROR, id=f"{h}-env-{m}")
        for h, flag in HARNESSES for m in BAD_MODELS
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra"], {}, {"parent": "agy", "routing": AIMODEL}, "cross-harness child", id=f"{h}-cross-harness")
        for h, flag in HARNESSES
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra"], {}, {"role": "security-reviewer", "routing": AIMODEL}, "this role requires agy ([routing] agy_roles)", id=f"{h}-agy-role")
        for h, flag in HARNESSES
    ] + [
        pytest.param(h, [], {}, {"routing": AIMODEL}, "one explicit model required", id=f"{h}-no-model")
        for h, _ in HARNESSES
    ] + [
        pytest.param(h, [flag, "gpt-6.3-astra", flag, "gpt-6.3-astra"], {}, {"routing": AIMODEL}, "one explicit model required", id=f"{h}-two-models")
        for h, flag in HARNESSES
    ] + [
        pytest.param("codex", ["-m", "gpt-6.3-astra", "-c", 'model="gemini-helium-high"'], {}, {"routing": AIMODEL}, "resolve Codex configuration before dispatch", id="codex-config"),
        pytest.param("claude", ["--model", "gpt-6.3-astra", "--settings", '{"model":"gemini-helium-high"}'], {}, {"routing": AIMODEL}, GPT_ERROR, id="claude-settings"),
        pytest.param("claude", ["--model", "claude-opus-5-5"], {}, {}, None, id="claude-launch-opus"),
        pytest.param("claude", ["--model", "gpt-6.3-astra", "--settings", '{"model":"gpt-6.3-astra"}'], {}, {"routing": AIMODEL}, None, id="claude-valid-settings"),
    ],
)
def test_validate_launch(harness, argv, env, options, reason):
    with nullcontext() if reason is None else pytest.raises(ValueError, match=re.escape(reason)):
        assert validate_launch(harness, argv, env, **options) is None

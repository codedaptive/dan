"""rr.modelline: one check per model_line row in DESIGN.md (ruling R5 levels), the refusals, and FIRST_ROUND."""
import pytest

from rr.modelline import FIRST_ROUND, model_line


def test_claude_row():
    ml = model_line("claude-opus-5-5", "xhigh")
    assert ml.model_field == "claude-opus-5-5"
    assert ml.effort_field == "xhigh"
    assert ml.env == {}
    assert ml.effort_label == "xhigh"


def test_gpt_sol_row():
    ml = model_line("gpt-6.1-sol", "xhigh")
    assert ml.model_field == "gpt-6.1-sol(xhigh)[1m]"
    assert ml.effort_field == "xhigh"
    assert ml.env == {}
    assert ml.effort_label == "xhigh"


def test_gpt_luna_row():
    ml = model_line("gpt-6-luna", "low")
    assert ml.model_field == "gpt-6-luna(low)[1m]"
    assert ml.effort_field == "low"
    assert ml.env == {}
    assert ml.effort_label == "low"


def test_grok_row():
    ml = model_line("grok-4.7", "high")
    assert ml.model_field == "grok-4.7(high)"
    assert ml.effort_field == "high"
    assert ml.env == {"CLAUDE_CODE_MAX_CONTEXT_TOKENS": "500000"}
    assert ml.effort_label == "high"


def test_glm_flash_row_has_no_suffix():
    # Effort reaches glm-5.3-flash only through the effort: line, so the name carries no level.
    ml = model_line("glm-5.3-flash", "max")
    assert ml.model_field == "glm-5.3-flash[1m]"
    assert ml.effort_field == "max"
    assert ml.env == {}
    assert ml.effort_label == "max"


def test_deepseek_flash_default_row():
    ml = model_line("deepseek-flash", None)
    assert ml.model_field == "deepseek-flash[1m]"
    assert ml.effort_field is None
    assert ml.env == {}
    assert ml.effort_label == "default"


def test_glm_default_level_string():
    ml = model_line("glm-5.3", "default")
    assert ml.model_field == "glm-5.3[1m]"
    assert ml.effort_field is None
    assert ml.env == {}
    assert ml.effort_label == "default"


def test_qwen_default_row():
    ml = model_line("qwen3.8-max", None)
    assert ml.model_field == "qwen3.8-max"
    assert ml.effort_field is None
    assert ml.env == {"CLAUDE_CODE_MAX_CONTEXT_TOKENS": "983616"}
    assert ml.effort_label == "default"


@pytest.mark.parametrize("model,level", [
    ("no-such-model", "high"),
    ("deepseek-flash", "high"),
    ("glm-5.3", "max"),
    ("qwen3.8-max", "high"),
    ("grok-4.7", "max"),
    ("grok-4.7", "medium"),
    ("gpt-6.1-sol", None),
    ("claude-opus-5-5", "ultra"),
])
def test_refused(model, level):
    with pytest.raises(ValueError):
        model_line(model, level)


def test_first_round():
    assert FIRST_ROUND == [
        ("gpt-6.1-sol", "xhigh"),
        ("claude-opus-5-5", "xhigh"),
        ("gpt-6.1-terra", "max"),
        ("deepseek-flash", None),
    ]
    for model, level in FIRST_ROUND:
        model_line(model, level)

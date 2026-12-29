from dataclasses import FrozenInstanceError

import pytest

from dan.model.check_reported_model import check_reported_model
from dan.model.model_family_mismatch import ModelFamilyMismatch


@pytest.mark.parametrize(
    "assigned,reported,grok_models,expected",
    [
        pytest.param("claude-opus-5-5", "claude-sonnet-5-5", (), None, id="claude-family"),
        pytest.param("gpt-6.3-astra", "gpt-6.1-terra", (), None, id="gpt-family"),
        pytest.param("gemini-4-neon-high", "gemini-helium-high", (), None, id="agy-family"),
        pytest.param("grok-4", "grok-4-fast", ("grok-4", "grok-4-fast"), None, id="installed-grok-family"),
        pytest.param("claude-opus-5-5", "gpt-6.3-astra", (),
                     ModelFamilyMismatch("claude-opus-5-5", "gpt-6.3-astra"), id="different-families"),
        pytest.param("grok-4", "claude-sonnet-5-5", ("grok-4",),
                     ModelFamilyMismatch("grok-4", "claude-sonnet-5-5"), id="grok-reported-claude"),
        pytest.param("claude-opus-5-5", "unknown-model", (),
                     ModelFamilyMismatch("claude-opus-5-5", "unknown-model"), id="unknown-reported"),
    ],
)
def test_check_reported_model(assigned, reported, grok_models, expected):
    actual = check_reported_model(assigned, reported, grok_models=grok_models)
    assert actual == expected
    if expected is not None:
        with pytest.raises(FrozenInstanceError):
            actual.assigned = "changed"

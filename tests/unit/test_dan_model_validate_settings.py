# codechi:test zut
import re
from contextlib import nullcontext

import pytest

from dan.model.model_refused import ModelRefused
from dan.model.validate_settings import validate_settings
from test_dan_model_route import AIMODEL, BAD_MODEL_HARNESSES, BAD_MODELS, GPT_ERROR


@pytest.mark.parametrize(
    "values,routing,reason,fields",
    [
        pytest.param({"lane_class": {"x": {"model": m}}}, AIMODEL, GPT_ERROR, (m, "model", BAD_MODEL_HARNESSES[m]), id=f"nested-{m}")
        for m in BAD_MODELS
    ] + [
        pytest.param({"ANTHROPIC_DEFAULT_OPUS_MODEL": "claude-opus-5-5"}, AIMODEL, f"{GPT_ERROR} ([routing] families)", ("claude-opus-5-5", "ANTHROPIC_DEFAULT_OPUS_MODEL", ("claude",)), id="aimodel-opus-default"),
        pytest.param({"lane_class": {"x": {"model": "gpt-6.3-astra"}}}, AIMODEL, None, None, id="nested-gpt"),
        pytest.param({}, None, None, None, id="empty"),
        pytest.param({"model": "  ", "availableModels": [""]}, None, None, None, id="blank-model"),
        pytest.param({"models": "x"}, None, "unrecognized model list", (None, "models", ()), id="unrecognized-model-list"),
        pytest.param({"allowedModels": ["gpt-6.3-astra", "gpt-6.1-terra"]}, AIMODEL, None, None, id="allowed-models"),
    ] + [
        pytest.param({key: ["gpt-6.3-astra", model]}, AIMODEL, reason, (model, key, ()) if reason else None, id=f"{key}-{model}")
        for key in ("available_models", "allowed_models", "available-models", "allowed-models")
        for model, reason in (("gpt-6.2-sol", GPT_ERROR), ("gpt-6.1-terra", None))
    ],
)
def test_validate_settings(values, routing, reason, fields):
    with nullcontext() if reason is None else pytest.raises(ValueError, match=re.escape(reason)) as caught:
        assert validate_settings(values, routing=routing) is None
    if fields is not None:
        assert isinstance(caught.value, ModelRefused)
        assert (caught.value.model, caught.value.source, caught.value.harnesses) == fields

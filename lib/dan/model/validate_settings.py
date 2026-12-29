from functools import partial

from .model_refused import ModelRefused
from .route import route


def _check_setting(key, value, check, harness):
    if isinstance(value, str) and value.strip() == "":
        return
    if harness == "agy" and "fallback" in key.lower():
        raise ModelRefused("agy cannot fall back", model=value, source=key)
    try:
        check(value)
    except ModelRefused as e:
        raise e.with_source(key) from None


def _walk(values, check, harness):
    if isinstance(values, list):
        for item in values:
            _walk(item, check, harness)
    if not isinstance(values, dict):
        return
    for key, value in values.items():
        name = key.lower().replace("-", "_")
        if name in ("model", "fallback", "fallbackmodel", "primary") or name.endswith(("_model", "_fallback")):
            _check_setting(key, value, check, harness)
        elif name in ("availablemodels", "available_models", "allowedmodels", "allowed_models", "models"):
            if not isinstance(value, list):
                raise ModelRefused("unrecognized model list", model=None, source=key)
            for entry in value:
                _check_setting(key, entry, check, harness)
        else:
            _walk(value, check, harness)


def validate_settings(values: object, *, harness: str = "claude", parent: str | None = None,
                      routing: dict | None = None, grok_models: list[str] | tuple[str, ...] = ()) -> None:
    check = partial(route, harness, parent=parent, routing=routing, grok_models=grok_models)
    _walk(values, check, harness)

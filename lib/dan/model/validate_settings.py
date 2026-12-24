from .model_refused import ModelRefused
from .route import route


def _check_setting(key, value, routing):
    if isinstance(value, str) and value.strip() == "":
        return
    try:
        route("claude", value, routing=routing)
    except ModelRefused as e:
        raise e.with_source(key) from None


def validate_settings(values: object, *, routing: dict | None = None) -> None:
    if isinstance(values, list):
        for item in values:
            validate_settings(item, routing=routing)
    if not isinstance(values, dict):
        return
    for key, value in values.items():
        name = key.lower().replace("-", "_")
        if name in ("model", "fallback", "fallbackmodel", "primary") or name.endswith(("_model", "_fallback")):
            _check_setting(key, value, routing)
        elif name in ("availablemodels", "available_models", "allowedmodels", "allowed_models", "models"):
            if not isinstance(value, list):
                raise ModelRefused("unrecognized model list", model=None, source=key)
            for entry in value:
                _check_setting(key, entry, routing)
        else:
            validate_settings(value, routing=routing)

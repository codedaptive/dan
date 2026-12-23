from .route import route


def validate_settings(values: object, *, routing: dict | None = None) -> None:
    if isinstance(values, list):
        for item in values:
            validate_settings(item, routing=routing)
    if not isinstance(values, dict):
        return
    for key, value in values.items():
        name = key.lower().replace("-", "_")
        if name in ("model", "fallback", "fallbackmodel", "primary") or name.endswith(("_model", "_fallback")):
            route("claude", value, routing=routing)
        elif name in ("availablemodels", "available_models", "allowedmodels", "allowed_models", "models"):
            if not isinstance(value, list):
                raise ValueError("unrecognized model list")
            for entry in value:
                route("claude", entry, routing=routing)
        else:
            validate_settings(value, routing=routing)

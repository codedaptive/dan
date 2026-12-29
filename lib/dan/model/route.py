from .model_families import MODEL_FAMILIES
from .model_family import model_family
from .model_refused import ModelRefused


def family_of(model: object, grok_models: list[str] | tuple[str, ...] = ()) -> str | None:
    name = model_family(model)
    if name is None and model in grok_models:
        return "grok"
    return name


def _family(harness, model, grok_models):
    name = family_of(model, grok_models)
    if name is None:
        return None
    return name if harness in MODEL_FAMILIES[name]["harnesses"] else None


def _check_installed(grok_models):
    if not isinstance(grok_models, (list, tuple)) or not all(
            isinstance(name, str) and name.strip() for name in grok_models):
        raise ValueError("[grok] models: expected a list of model strings")


def _check_child(harness, parent, model, fallback):
    if parent is None or parent == harness:
        return
    for source, name in (("primary", model), ("fallback", fallback)):
        if name is not None and ((parent, harness) != ("codex", "claude") or model_family(name) != "claude"):
            raise ModelRefused("cross-harness child", model=name, source=source)


def _check_inputs(harness, model, routing):
    if not any(harness in row["harnesses"] for row in MODEL_FAMILIES.values()):
        raise ValueError("unrecognized harness")
    if not isinstance(model, str):
        raise ModelRefused("missing model", model=model, source="primary")
    for key in ("families", "fallback_families"):
        for name in routing.get(key, ()):
            if name not in MODEL_FAMILIES:
                raise ValueError(f"[routing] {key}: unknown family {name!r}")


def _check_primary(harness, model, agy_role, routing, grok_models):
    family = _family(harness, model, grok_models)
    allowed = {name for name in routing.get("families", MODEL_FAMILIES)
               if harness in MODEL_FAMILIES[name]["harnesses"]}
    if family not in allowed:
        if allowed == {"gpt"}:
            reason = "only an explicit approved GPT model is allowed"
            if family is not None:
                reason += " ([routing] families)"
            raise ModelRefused(reason, model=model, source="primary")
        if family is not None:
            raise ModelRefused("model not allowed by [routing] families", model=model, source="primary")
        if harness == "agy":
            raise ModelRefused("unknown agy model", model=model, source="primary")
        raise ModelRefused("model not allowed in this harness", model=model, source="primary")
    if agy_role and model != routing.get("agy_role_model", model):
        raise ModelRefused("unexpected primary for Neon seat ([routing] agy_role_model)",
                           model=model, source="primary")


def _check_fallback(harness, fallback, routing, grok_models):
    family = _family(harness, fallback, grok_models)
    if family is None:
        raise ModelRefused("invalid fallback", model=fallback, source="fallback")
    key = "fallback_families" if "fallback_families" in routing else "families"
    if family not in routing.get(key, MODEL_FAMILIES):
        raise ModelRefused(f"invalid fallback ([routing] {key})", model=fallback, source="fallback")


def route(harness: str, model: object, *, role: str | None = None, fallback: object = None,
          parent: str | None = None, routing: dict | None = None,
          grok_models: list[str] | tuple[str, ...] = ()) -> None:
    routing = routing or {}
    _check_inputs(harness, model, routing)
    _check_installed(grok_models)
    _check_child(harness, parent, model, fallback)
    agy_role = role in routing.get("agy_roles", ())
    if agy_role and harness != "agy":
        raise ModelRefused("this role requires agy ([routing] agy_roles)", model=model, source="primary")
    if harness == "agy" and fallback is not None:
        raise ValueError("agy cannot fall back")
    _check_primary(harness, model, agy_role, routing, grok_models)
    if fallback is not None:
        _check_fallback(harness, fallback, routing, grok_models)

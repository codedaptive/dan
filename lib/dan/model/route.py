from .model_families import MODEL_FAMILIES
from .model_family import model_family
from .model_refused import ModelRefused


def _family(harness, model):
    name = model_family(model)
    return name if name is not None and harness in MODEL_FAMILIES[name]["harnesses"] else None


def _check_inputs(harness, model, routing):
    if not any(harness in row["harnesses"] for row in MODEL_FAMILIES.values()):
        raise ValueError("unrecognized harness")
    if not isinstance(model, str):
        raise ModelRefused("missing model", model=model, source="primary")
    for key in ("families", "fallback_families"):
        for name in routing.get(key, ()):
            if name not in MODEL_FAMILIES:
                raise ValueError(f"[routing] {key}: unknown family {name!r}")


def _check_primary(harness, model, agy_role, routing):
    family = _family(harness, model)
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


def _check_fallback(harness, fallback, routing):
    family = _family(harness, fallback)
    if family is None:
        raise ModelRefused("invalid fallback", model=fallback, source="fallback")
    key = "fallback_families" if "fallback_families" in routing else "families"
    if family not in routing.get(key, MODEL_FAMILIES):
        raise ModelRefused(f"invalid fallback ([routing] {key})", model=fallback, source="fallback")


def route(harness: str, model: object, *, role: str | None = None, fallback: object = None,
          parent: str | None = None, routing: dict | None = None) -> None:
    routing = routing or {}
    _check_inputs(harness, model, routing)
    if parent is not None and parent != harness:
        raise ValueError("cross-harness child")
    agy_role = role in routing.get("agy_roles", ())
    if agy_role and harness != "agy":
        raise ModelRefused("this role requires agy ([routing] agy_roles)", model=model, source="primary")
    if harness == "agy" and fallback is not None:
        raise ValueError("agy cannot fall back")
    _check_primary(harness, model, agy_role, routing)
    if fallback is not None:
        _check_fallback(harness, fallback, routing)

import re

from .model_families import MODEL_FAMILIES


def _family(harness, model):
    if not isinstance(model, str):
        return None
    for name, row in MODEL_FAMILIES.items():
        if row["pattern"] is not None and re.fullmatch(row["pattern"], model):
            return name if harness in row["harnesses"] else None
    return None


def _check_inputs(harness, model, routing):
    if not any(harness in row["harnesses"] for row in MODEL_FAMILIES.values()):
        raise ValueError("unrecognized harness")
    if not isinstance(model, str):
        raise ValueError("missing model")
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
            raise ValueError(reason if family is None else reason + " ([routing] families)")
        if family is not None:
            raise ValueError("model not allowed by [routing] families")
        if harness == "agy":
            raise ValueError("unknown agy model")
        raise ValueError("model not allowed in this harness")
    if agy_role and model != routing.get("agy_role_model", model):
        raise ValueError("unexpected primary for Neon seat ([routing] agy_role_model)")


def _check_fallback(harness, fallback, routing):
    family = _family(harness, fallback)
    if family is None:
        raise ValueError("invalid fallback")
    key = "fallback_families" if "fallback_families" in routing else "families"
    if family not in routing.get(key, MODEL_FAMILIES):
        raise ValueError(f"invalid fallback ([routing] {key})")


def route(harness: str, model: object, *, role: str | None = None, fallback: object = None,
          parent: str | None = None, routing: dict | None = None) -> None:
    routing = routing or {}
    _check_inputs(harness, model, routing)
    if parent is not None and parent != harness:
        raise ValueError("cross-harness child")
    agy_role = role in routing.get("agy_roles", ())
    if agy_role and harness != "agy":
        raise ValueError("this role requires agy ([routing] agy_roles)")
    if harness == "agy" and fallback is not None:
        raise ValueError("agy cannot fall back")
    _check_primary(harness, model, agy_role, routing)
    if fallback is not None:
        _check_fallback(harness, fallback, routing)

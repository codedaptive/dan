import json
import re

from dan.model.model_families import MODEL_FAMILIES
from dan.model.route import route
from dan.model.validate_launch import validate_launch
from dan.model.validate_settings import validate_settings


_HARNESS = "claude"


def _refusal(seat, source, model, reason):
    harnesses = "none"
    for row in MODEL_FAMILIES.values():
        if row["pattern"] and isinstance(model, str) and re.fullmatch(row["pattern"], model):
            harnesses = ", ".join(row["harnesses"]) or "none"
            break
    return (f"{seat}: launch refused: model {model} from {source}: {reason} "
            f"(allowed harnesses: {harnesses})")


def _slices(argv):
    flags, models, inline = [], [], []
    words = iter(argv)
    for word in words:
        if word == "--":
            break
        flag, equals, value = word.partition("=")
        if flag == "--settings":
            inline.append(value if equals else next(words, None))
            continue
        flags.append(word)
        if flag in ("--model", "-m", "--fallback-model"):
            if not equals:
                value = next(words, None)
                if value is not None:
                    flags.append(value)
            models.append((flag, value))
    return flags, models, inline


def _flag_source(models, role, routing, reason):
    selected = []
    fallback = None
    for flag, model in models:
        try:
            route(_HARNESS, model, role=role, routing=routing)
        except ValueError as error:
            if str(error) == str(reason):
                return flag, model
        if flag == "--fallback-model":
            fallback = model
        elif model is not None:
            selected.append(model)
    if fallback is not None and len(selected) == 1:
        try:
            route(_HARNESS, selected[0], fallback=fallback, role=role, routing=routing)
        except ValueError as error:
            if str(error) == str(reason):
                return "--fallback-model", fallback
    return "flags", ", ".join(selected) or "none"


def _setting_source(values, routing):
    if isinstance(values, list):
        for item in values:
            if found := _setting_source(item, routing):
                return found
    if not isinstance(values, dict):
        return None
    for key, value in values.items():
        try:
            validate_settings({key: value}, routing=routing)
        except ValueError:
            if isinstance(value, list):
                value = _bad_entry(key, value, routing)
            return _setting_source(value, routing) or (key, value)
    return None


def _bad_entry(key, entries, routing):
    for item in entries:
        try:
            validate_settings({key: [item]}, routing=routing)
        except ValueError:
            return item
    return entries


def check_launch(seat: str, argv: list[str], env: dict, settings: dict | None, *,
                 routing: dict | None = None, role: str | None = None) -> str | None:
    flags, models, inline = _slices(argv)
    try:
        validate_launch(_HARNESS, flags, {}, role=role, routing=routing)
    except ValueError as reason:
        return _refusal(seat, *_flag_source(models, role, routing, reason), reason)

    for raw in inline:
        option = ["--settings"] if raw is None else ["--settings", raw]
        try:
            validate_launch(_HARNESS, flags + option, {}, role=role, routing=routing)
        except ValueError as reason:
            try:
                values = json.loads(raw) if raw else None
            except ValueError:
                values = None
            if isinstance(values, dict) and (found := _setting_source(values, routing)):
                return _refusal(seat, f"settings {found[0]}", found[1], reason)
            return _refusal(seat, "settings", raw, reason)

    for source, values in (("settings", settings), ("env", env)):
        try:
            validate_settings(values, routing=routing)
        except ValueError as reason:
            key, model = _setting_source(values, routing)
            return _refusal(seat, f"{source} {key}", model, reason)
    return None

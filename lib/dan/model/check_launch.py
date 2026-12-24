from collections.abc import Iterable
from pathlib import Path

from .model_families import MODEL_FAMILIES
from .model_family import model_family
from .model_refused import ModelRefused
from .validate_launch import validate_launch
from .validate_settings import validate_settings


def check_launch(
    seat: str,
    argv: list[str] | tuple[str, ...],
    env: dict,
    settings: dict,
    *,
    routing: dict | None = None,
    role: str | None = None,
    settings_files: Iterable[tuple[str | Path, object]] = (),
) -> None:
    try:
        validate_launch("claude", argv, env, role=role, routing=routing)
    except ValueError as error:
        raise _refusal(seat, *_launch_source(routing, settings_files, error)) from error
    for path, parsed in (("--settings", settings), *settings_files):
        if found := _file_source(str(path), parsed, routing):
            reason = found[2]
            raise _refusal(seat, *found) from (reason if isinstance(reason, BaseException) else None)


def _refusal(seat, source, model, reason):
    if not isinstance(model, str):
        return ModelRefused(f"{seat}: refused {source}: {reason}", model=None, source=source)
    family = model_family(model)
    allowed = "no family matches the model"
    if family is not None:
        allowed = "allowed harnesses: " + ", ".join(MODEL_FAMILIES[family]["harnesses"])
    return ModelRefused(f"{seat}: refused model {model} from {source}: {reason}; {allowed}",
                        model=model, source=source)


def _setting_source(values, routing):
    try:
        validate_settings(values, routing=routing)
    except ModelRefused as error:
        return error.source, error.model, error
    return None


def _launch_source(routing, settings_files, error):
    if not isinstance(error, ModelRefused):
        return "launch line", None, error
    if error.source != "--model" or error.model is not None:
        return error.source, error.model, error
    for path, parsed in settings_files:
        if not isinstance(parsed, dict):
            continue
        found = _file_source(str(path), parsed, routing)
        if found and found[1] is not None:
            return found
    return "--model", None, error


def _file_source(path, parsed, routing):
    if isinstance(parsed, BaseException):
        return path, None, parsed
    if not isinstance(parsed, dict):
        return path, None, "settings must be an object"
    try:
        if found := _setting_source(parsed, routing):
            source, model, reason = found
            return f"{path} ({source})", model, reason
    except ValueError as error:
        return path, None, error
    return None

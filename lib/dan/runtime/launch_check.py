from __future__ import annotations

import json
import re
from pathlib import Path

from dan.model.model_families import MODEL_FAMILIES
from dan.model.route import route
from dan.model.validate_launch import validate_launch
from dan.model.validate_settings import validate_settings
from dan.runtime.launch_refused import LaunchRefused


def check_launch(files, home, *, argv, env, settings, cwd, isolate, routing, name, display, model) -> None:
    seat = f"{display} ({name})"
    try:
        validate_launch("claude", argv, env, role=name, routing=routing)
    except ValueError as error:
        source, value, reason = _launch_source(argv, name, model, env, settings, routing, error)
        raise _refusal(seat, source, value, reason) from error
    for path in _settings_files(files, home, cwd, isolate):
        _check_file(files, path, routing, seat)


def _refusal(seat, source, model, reason):
    if not isinstance(model, str):
        return LaunchRefused(f"{seat}: refused {source}: {reason}")
    allowed = "no family matches the model"
    for family in MODEL_FAMILIES.values():
        pattern = family["pattern"]
        if pattern is not None and re.fullmatch(pattern, model):
            allowed = "allowed harnesses: " + ", ".join(family["harnesses"])
            break
    return LaunchRefused(f"{seat}: refused model {model} from {source}: {reason}; {allowed}")


def _bad_setting(values, routing):
    for key, value in values.items():
        entries = value if isinstance(value, list) else [value]
        for entry in entries:
            try:
                validate_settings({key: [entry] if isinstance(value, list) else entry}, routing=routing)
            except ValueError:
                if isinstance(entry, dict):
                    return _bad_setting(entry, routing) or (key, None)
                return key, entry if isinstance(entry, str) else None
    return None


def _launch_source(argv, name, model, env, settings, routing, error):
    if not model:
        try:
            validate_launch("claude", argv, {}, role=name, routing=routing)
        except ValueError as missing:
            return "--model", None, missing
        return "--model", None, error
    try:
        route("claude", model, role=name, routing=routing)
    except ValueError:
        return "--model", str(model), error
    if bad := _bad_setting(env, routing):
        return (*bad, error)
    if bad := _bad_setting(settings, routing):
        return f"--settings ({bad[0]})", bad[1], error
    return "launch line", model, error


def _settings_files(files, home, cwd, isolate):
    folder = Path(cwd) / ".claude"
    paths = [folder / "settings.json"]
    ignore = folder / ".gitignore"
    if not files.exists(ignore) or files.read_text(ignore).strip() != "*":
        paths.append(folder / "settings.local.json")
    if not isolate:
        paths.append(Path(home) / ".claude" / "settings.json")
    seen = set()
    for path in paths:
        if not files.exists(path):
            continue
        resolved = files.resolve(path)
        if resolved not in seen:
            seen.add(resolved)
            yield path


def _check_file(files, path, routing, seat):
    try:
        parsed = json.loads(files.read_text(path))
        if not isinstance(parsed, dict):
            raise ValueError("settings must be an object")
    except (ValueError, OSError) as error:
        raise _refusal(seat, path, None, error) from error
    try:
        validate_settings(parsed, routing=routing)
    except ValueError as error:
        key, value = _bad_setting(parsed, routing) or ("settings", None)
        raise _refusal(seat, f"{path} ({key})", value, error) from error

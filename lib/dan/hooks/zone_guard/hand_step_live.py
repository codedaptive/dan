from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import tomllib

from dan.hooks.zone_guard.brace_targets import brace_targets
from dan.hooks.zone_guard.hand_step_folder import hand_step_folder
from dan.hooks.zone_guard.punctuation_value import punctuation_value
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.short_option_values import short_option_values


def _run_words(ctx, words):
    for word in words:
        targets = brace_targets(ctx, word)
        if targets is None:
            raise ValueError("too many brace expansions")
        for _, expanded in targets:
            if expanded is None or "`" in expanded:
                raise ValueError("unknown run argument")
            yield expanded
        if "$" in word or all(part != word for part, _ in targets):
            yield word


def _option_values(word):
    yield word
    yield from short_option_values(word)


def _candidates(word):
    values = set(_option_values(word))
    if (value := punctuation_value(word)) is not None:
        values.add(value)
    if word.startswith("-") and "=" in word:
        values.add(word.partition("=")[2])
    for candidate in tuple(values):
        for piece in re.split("[,=:]", candidate):
            values.update(_option_values(piece))
    return values


def _run_paths(ctx, cwd, words):
    paths = [Path(resolve(ctx, cwd, ctx.cwd))]
    for word in _run_words(ctx, words):
        for value in _candidates(word):
            paths.append(Path(resolve(ctx, value, cwd)))
    return paths


def _covers(ctx, path, paths, now):
    record = tomllib.loads(ctx.ports.files.read_text(path))
    if not all(isinstance(record.get(key), str) for key in ("folder", "tool", "reason", "by")):
        return False
    written, expires = record.get("written"), record.get("expires")
    if not all(isinstance(t, datetime) and t.utcoffset() is not None for t in (written, expires)):
        return False
    if not written <= now < expires or expires - written > timedelta(hours=4):
        return False
    folder = resolve(ctx, record["folder"], ctx.cwd)
    return all(target.is_relative_to(folder) for target in paths)


def hand_step_live(ctx, cwd: str | None, words: list[str]) -> bool:
    if cwd is None:
        return False
    folder = hand_step_folder(ctx)
    if folder is None:
        return False
    try:
        paths = _run_paths(ctx, cwd, words)
        records = ctx.ports.files.glob(folder, "*.toml")
    except (OSError, ValueError, RuntimeError):
        return False
    now = datetime.fromtimestamp(ctx.ports.clock.now(), timezone.utc)
    for path in records:
        try:
            if _covers(ctx, path, paths, now):
                return True
        except (OSError, ValueError, RuntimeError):
            continue
    return False

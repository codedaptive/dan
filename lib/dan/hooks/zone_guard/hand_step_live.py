from datetime import datetime, timedelta, timezone
from pathlib import Path
from string import ascii_letters
import re
import tomllib

from dan.hooks.words.brace_words import brace_words
from dan.hooks.zone_guard.expand_target import expand_target
from dan.hooks.zone_guard.hand_step_folder import hand_step_folder
from dan.hooks.zone_guard.resolve import resolve


def _run_words(ctx, words):
    for word in words:
        variants = brace_words(word)
        if variants is None:
            raise ValueError("too many brace expansions")
        for variant in variants:
            expanded = expand_target(ctx, variant)
            if expanded is None or "`" in expanded:
                raise ValueError("unknown run argument")
            yield expanded
        if word not in variants or "$" in word:
            yield word


def _option_values(word):
    yield word
    if word.startswith("-") and not word.startswith("--"):
        yield word[1:].lstrip(ascii_letters)


def _candidates(word):
    values = set(_option_values(word))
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
            if value.startswith(("/", "~")) or ".." in value:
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

import tomllib
from collections.abc import Iterator, Mapping
from itertools import pairwise
from pathlib import Path

from dan.hooks.words.cargo_subcommand import cargo_subcommand

_BUILTIN = frozenset((
    "add", "bench", "build", "check", "clean", "config", "doc", "fetch", "fix", "generate-lockfile", "help", "info",
    "init", "install", "locate-project", "login", "logout", "metadata", "new", "owner", "package", "pkgid", "publish",
    "read-manifest", "remove", "report", "run", "rustc", "rustdoc", "search", "test", "tree", "uninstall", "update",
    "vendor", "verify-project", "version", "yank",
))
_STEPS = 16


def _entry(text: str, name: str) -> object:
    try:
        table = tomllib.loads(text).get("alias")
    except (ValueError, RecursionError):
        return None
    return table.get(name) if isinstance(table, dict) else None


def _config_texts(ctx, cwd: str | None, env: Mapping[str, str]) -> Iterator[str]:
    here = Path(ctx.ports.files.realpath(cwd or ctx.cwd))
    home = here / ctx.expand(env.get("CARGO_HOME") or f"{ctx.HOME}/.cargo")
    for folder in (*(parent / ".cargo" for parent in (here, *here.parents)), home):
        for file in (folder / "config", folder / "config.toml"):
            try:
                yield ctx.ports.files.read_text(file)
            except (OSError, ValueError):
                continue


def _values(ctx, words: list[str], name: str, cwd: str | None, env: Mapping[str, str]) -> Iterator[object]:
    options = [word.removeprefix("--config=") for previous, word in pairwise(words)
               if previous == "--config" or word.startswith("--config=")]
    for option in reversed(options):
        yield _entry(option, name)
    yield env.get(f"CARGO_ALIAS_{name.upper().replace('-', '_').replace('.', '_')}")
    for text in _config_texts(ctx, cwd, env):
        yield _entry(text, name)


def cargo_alias(ctx, words: list[str], cwd: str | None, envs: Mapping[str, str]) -> list[str]:
    """The cargo command `words` with its subcommand replaced by the alias it names, and that alias's by the next, up
    to _STEPS times. An alias is read where cargo reads it, the first found winning: `--config alias.NAME=...` (the
    last one first), CARGO_ALIAS_<NAME> in `envs` or the session's environment, `[alias]` in .cargo/config and
    .cargo/config.toml from `cwd` (None: the session's folder) up through its parents, then in $CARGO_HOME. A builtin
    subcommand is never an alias."""
    env = {**ctx.env, **envs}
    for _ in range(_STEPS):
        at = next((k for k in range(1, len(words)) if cargo_subcommand(words[1:k + 1])), None)
        if at is None or words[at] in _BUILTIN:
            return words
        value = next((found for found in _values(ctx, words, words[at], cwd, env) if found is not None), None)
        if not isinstance(value, (str, list)):
            return words
        expansion = value.split() if isinstance(value, str) else [str(word) for word in value]
        words = [*words[:at], *expansion, *words[at + 1:]]
    return words

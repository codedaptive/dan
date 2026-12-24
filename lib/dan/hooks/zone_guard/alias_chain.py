import shlex
from collections.abc import Callable, Iterator

from dan.hooks.words.git_globals import git_globals
from dan.hooks.zone_guard.option_aliases import config_includes, option_aliases


def alias_chain(words: list[str], aliases: dict[str, str], envs: dict[str, str],
                lookup: Callable[[str, list[str]], str | None] | None = None,
                unknown: list[str] | None = None, includes: list[str] | None = None) -> Iterator[list[str]]:
    """Yield the git subcommand and arguments before and after each alias expansion."""
    aliases = aliases.copy()
    extra: list[str] = []
    seen: set[str] = set()
    yield words
    while words[0].lower() not in seen:
        seen.add(words[0].lower())
        expansion = aliases.get(words[0].lower())
        if expansion is None and lookup is not None:
            expansion = lookup(words[0], extra)
        if not expansion:
            return
        if expansion.startswith("!"):
            yield [expansion]
            return
        try:
            expanded = shlex.split(expansion)
        except ValueError:
            return
        start = git_globals(["git", *expanded], envs)[2] - 1
        if start >= len(expanded):
            return
        added, unread = option_aliases(expanded[:start], envs, argv_only=True)
        aliases.update(added)
        if unknown is not None:
            unknown += unread
        if includes is not None:
            includes += config_includes(expanded[:start], {})
        extra += expanded[:start]
        words = expanded[start:] + words[1:]
        yield words

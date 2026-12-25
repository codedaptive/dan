import shlex
from collections.abc import Callable, Iterator

from dan.hooks.words.git_globals import git_globals
from dan.hooks.zone_guard.config_includes import config_includes
from dan.hooks.zone_guard.option_aliases import option_aliases
from dan.hooks.zone_guard.unread_option import UnreadOption


def _found(name, aliases, lookup, extra):
    expansion = aliases.get(name.lower())
    return lookup(name, extra) if expansion is None and lookup is not None else expansion


def _carry(options, envs, aliases, unknown, includes):
    added, unread = option_aliases(options, envs, argv_only=True)
    aliases.update(added)
    if unknown is not None:
        unknown += unread
    if includes is not None:
        includes += config_includes(options, {})


def alias_chain(words: list[str], aliases: dict[str, str], envs: dict[str, str],
                lookup: Callable[[str, list[str]], str | None] | None = None,
                unknown: list[UnreadOption] | None = None, includes: list[str] | None = None, *,
                resolve: Callable[[list[str], list[str], dict[str, str]], str | None] | None = None,
                ) -> Iterator[list[str]]:
    """Yield the git subcommand and arguments before and after each alias expansion.

    `resolve` replaces the reading of `aliases` and `lookup`: it is given the words, the global options the last
    expansion carried and the aliases set so far, and returns the expansion, or None to stop. With it the chain also
    goes on past an expansion that holds only global options, to the words after the alias."""
    aliases = aliases.copy()
    extra: list[str] = []
    options: list[str] = []
    seen: set[str] = set()
    yield words
    while words and words[0].lower() not in seen:
        seen.add(words[0].lower())
        expansion = resolve(words, options, aliases) if resolve else _found(words[0], aliases, lookup, extra)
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
        if start >= len(expanded) and not resolve:
            return
        options = expanded[:start]
        _carry(options, envs, aliases, unknown, includes)
        extra += options
        words = expanded[start:] + words[1:]
        yield words

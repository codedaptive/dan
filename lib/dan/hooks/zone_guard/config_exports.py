from collections.abc import Mapping
from os.path import basename

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.shell_lines import SHELL_STDIN
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.arithmetic_targets import arithmetic_targets
from dan.hooks.zone_guard.no_quotes import NO_QUOTES
from dan.hooks.zone_guard.option_aliases import CONFIG_POINTERS
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.setter_names import _NAME_OPTIONS, _SETTERS, setter_names
from dan.hooks.zone_guard.split_redirects import split_redirects
from dan.hooks.zone_guard.strip_keywords import strip_keywords


_CONFIG = (*CONFIG_POINTERS, "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS")
_GLOBAL = "GIT_CONFIG_GLOBAL"


def _dynamic(text: str) -> bool:
    return "$" in text or "`" in text


def _config(name: str) -> bool:
    return name in _CONFIG or name.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))


def _worktree_file(path: str) -> bool:
    return "/" in path and not _dynamic(path) and not path.startswith(("/", "~", "-")) and ".." not in path


def _unknown_command(words: list[str], whole: Mapping[str, bool]) -> bool:
    if not words:
        return False
    command = basename(words[0])
    if command in (".", "source"):
        return len(words) > 1 and not _worktree_file(words[1])
    return any(_dynamic(name) for name in setter_names(command, words[1:], whole))


def _env_unsets(raw: list[str]) -> bool:
    env = next((i for i, word in enumerate(raw) if basename(word) == "env"), len(raw))
    return any(word == "--unset" or (word[:1] == "-" and word[1:2] != "-" and word.endswith("u"))
               for word in raw[env + 1:])


def _sets_names(raw: list[str], words: list[str]) -> bool:
    command = basename(words[0]) if words else ""
    if declared_pairs([command]) is not None or command in (*_SETTERS, "for", "select", "unset", "zparseopts"):
        return True
    if command in _NAME_OPTIONS:
        return any(_NAME_OPTIONS[command].match(word) for word in words[1:])
    return _env_unsets(raw)


def _record(result: dict[str, str], name: str, value: str, indirect: bool) -> None:
    if not _config(name):
        return
    if indirect:
        value = "$" + name + value
    if name == "HOME" and result.get(name, value) != value:
        result[" conflicting HOME"] = result[name] = "$HOME"
    elif not _dynamic(result.get(name, "")):
        result[name] = value


def _settings(raw: list[str], words: list[str], result: dict[str, str], coproc: bool,
              whole: Mapping[str, bool]) -> None:
    if _unknown_command(words, whole):
        result[_GLOBAL] = "$"
    bare = coproc or _sets_names(raw, words)
    option = _NAME_OPTIONS.get(basename(words[0])) if words else None
    for word in raw:
        name, eq, value = word.partition("=")
        if option and (found := option.match(name)):
            name = name[found.end():]
        if eq or bare:
            _record(result, name.removesuffix("+").partition("[")[0], value, name.endswith("+") or not eq)


def _arithmetic(toks: list[str], result: dict[str, str]) -> None:
    for target in arithmetic_targets(toks):
        name = target.partition("[")[0]
        if _dynamic(name):
            result[_GLOBAL] = "$"
        else:
            _record(result, name, "", indirect=True)


def _texts(prefix: dict, words: list[str]):
    for key in (" split", " shell"):
        if prefix.get(key):
            yield prefix[key], bool(prefix.get(" reparsed"))
    if not words:
        return
    command = basename(words[0])
    if command == "eval":
        yield " ".join(words[1:]), True
    if command == "emulate" and "-c" in words[:-1]:
        yield words[words.index("-c") + 1], True
    if command == "trap":
        yield next((arg for arg in words[1:] if not arg.startswith("-")), ""), True


def _pending_segments(toks: list[str], whole: Mapping[str, bool]) -> list[tuple[list[str], Mapping[str, bool]]]:
    return [(segment, whole) for segment in reversed(segments(toks))]


def config_exports(toks: list[str], whole: Mapping[str, bool] = NO_QUOTES) -> dict[str, str]:
    result: dict[str, str] = {}
    _arithmetic(toks, result)
    pending = _pending_segments(toks, whole)
    while pending:
        segment, quoted = pending.pop()
        kept = strip_keywords(segment)
        raw, _ = split_redirects(kept)
        prefix, words = strip_prefix(raw)
        _settings(raw, words, result, "coproc" in segment[:len(segment) - len(kept)], quoted)
        if words and basename(words[0]) == "let":
            _arithmetic(["((", *words[1:]], result)
        for text, reparsed in _texts(prefix, words):
            if text == SHELL_STDIN and text not in raw:
                continue
            if reparsed and _dynamic(text):
                result[_GLOBAL] = "$"
            try:
                inner = tokens(text)
                pending.extend(_pending_segments(inner, NO_QUOTES))
            except ValueError:
                result[_GLOBAL] = "$"
                continue
            _arithmetic(inner, result)
    return result

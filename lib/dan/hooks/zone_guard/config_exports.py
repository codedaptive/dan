import re
from os.path import basename

from dan.hooks.words.declared_pairs import declared_pairs
from dan.hooks.words.shell_lines import SHELL_STDIN
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.arithmetic_targets import arithmetic_targets
from dan.hooks.zone_guard.option_aliases import CONFIG_POINTERS
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.split_redirects import split_redirects
from dan.hooks.zone_guard.strip_keywords import strip_keywords


_CONFIG = (*CONFIG_POINTERS, "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS")
_GLOBAL = "GIT_CONFIG_GLOBAL"
_SETTERS = ("read", "mapfile", "readarray", "getopts", "let")
_READ_VALUES = ("-p", "-d", "-t", "-n", "-N", "-u", "-i")
_NAME_OPTIONS = {"printf": re.compile(r"-v"), "wait": re.compile(r"-[fn]*p")}


def _dynamic(text: str) -> bool:
    return "$" in text or "`" in text


def _config(name: str) -> bool:
    return name in _CONFIG or name.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_"))


def _names(command: str, args: list[str]) -> list[str]:
    if command == "let":
        return [arg.partition("=")[0] for arg in args]
    if command == "getopts":
        return args[1:2]
    if command == "read":
        return [arg for flag, arg in zip(["", *args], args) if flag not in _READ_VALUES]
    if command in _NAME_OPTIONS:
        return [flag[found.end():] or arg for flag, arg in zip(args, [*args[1:], ""])
                if (found := _NAME_OPTIONS[command].match(flag))]
    declared = declared_pairs([command, *args])
    if declared is not None:
        return [name for name, _, _ in declared]
    return args if command in _SETTERS else []


def _worktree_file(path: str) -> bool:
    return "/" in path and not _dynamic(path) and not path.startswith(("/", "~", "-")) and ".." not in path


def _unknown_command(words: list[str]) -> bool:
    if not words:
        return False
    command = basename(words[0])
    if command in (".", "source"):
        return len(words) > 1 and not _worktree_file(words[1])
    return any(_dynamic(name) for name in _names(command, words[1:]))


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


def _settings(raw: list[str], words: list[str], result: dict[str, str], coproc: bool) -> None:
    if _unknown_command(words):
        result[_GLOBAL] = "$"
    bare = coproc or _sets_names(raw, words)
    option = _NAME_OPTIONS.get(basename(words[0])) if words else None
    for word in raw:
        name, eq, value = word.partition("=")
        if option and (found := option.match(name)):
            name = name[found.end():]
        appended = name.endswith("+")
        name = name.removesuffix("+").partition("[")[0]
        if _config(name) and (eq or bare) and not _dynamic(result.get(name, "")):
            result[name] = "$" + name + value if appended or not eq else value


def _arithmetic(toks: list[str], result: dict[str, str]) -> None:
    for target in arithmetic_targets(toks):
        name = target.partition("[")[0]
        if _dynamic(name):
            result[_GLOBAL] = "$"
        elif _config(name) and not _dynamic(result.get(name, "")):
            result[name] = "$" + name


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


def config_exports(toks: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    _arithmetic(toks, result)
    pending = segments(toks)[::-1]
    while pending:
        segment = pending.pop()
        kept = strip_keywords(segment)
        raw, _ = split_redirects(kept)
        prefix, words = strip_prefix(raw)
        _settings(raw, words, result, "coproc" in segment[:len(segment) - len(kept)])
        if words and basename(words[0]) == "let":
            _arithmetic(["((", *words[1:]], result)
        for text, reparsed in _texts(prefix, words):
            if text == SHELL_STDIN and text not in raw:
                continue
            if reparsed and _dynamic(text):
                result[_GLOBAL] = "$"
            try:
                inner = tokens(text)
                pending.extend(reversed(segments(inner)))
            except ValueError:
                result[_GLOBAL] = "$"
                continue
            _arithmetic(inner, result)
    return result

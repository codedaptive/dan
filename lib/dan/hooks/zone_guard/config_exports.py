from os.path import basename

from dan.hooks.words.shell_lines import SHELL_STDIN
from dan.hooks.words.strip_prefix import strip_prefix
from dan.hooks.words.tokens import tokens
from dan.hooks.zone_guard.option_aliases import CONFIG_POINTERS
from dan.hooks.zone_guard.segments import segments
from dan.hooks.zone_guard.split_redirects import split_redirects
from dan.hooks.zone_guard.strip_keywords import strip_keywords


_CONFIG = (*CONFIG_POINTERS, "GIT_CONFIG_COUNT", "GIT_CONFIG_PARAMETERS")
_DECLARATIONS = ("export", "declare", "typeset", "local", "readonly")
_GLOBAL = "GIT_CONFIG_GLOBAL"
_SETTERS = ("read", "mapfile", "readarray", "getopts", "let")
_READ_VALUES = ("-p", "-d", "-t", "-n", "-N", "-u", "-i")
_NAME_SETTERS = ("vared", "integer", "float")
_ARITH = ("=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "&=", "|=", "^=")


def _dynamic(text: str) -> bool:
    return "$" in text or "`" in text


def _names(command: str, args: list[str]) -> list[str]:
    if command == "let":
        return [arg.partition("=")[0] for arg in args]
    if command == "getopts":
        return args[1:2]
    if command == "read":
        return [arg for flag, arg in zip(["", *args], args) if flag not in _READ_VALUES]
    return args


def _unknown_command(words: list[str]) -> bool:
    if not words:
        return False
    command = basename(words[0])
    if command in (".", "source"):
        return len(words) > 1
    if command in _SETTERS:
        return any(_dynamic(arg) for arg in _names(command, words[1:]))
    if command == "printf":
        return any(_dynamic(arg) for flag, arg in zip(words[1:], words[2:]) if flag == "-v")
    return command in _DECLARATIONS and any(_dynamic(arg.partition("=")[0]) for arg in words[1:])


def _env_unsets(raw: list[str]) -> bool:
    env = next((i for i, word in enumerate(raw) if basename(word) == "env"), len(raw))
    return any(word == "--unset" or (word[:1] == "-" and word[1:2] != "-" and word.endswith("u"))
               for word in raw[env + 1:])


def _sets_names(raw: list[str], words: list[str]) -> bool:
    command = basename(words[0]) if words else ""
    if command in (*_DECLARATIONS, *_SETTERS, *_NAME_SETTERS, "for", "select", "unset"):
        return True
    if command == "wait":
        return "-p" in words[1:]
    return command == "printf" and any(word.startswith("-v") for word in words[1:]) or _env_unsets(raw)


def _unstep(word: str) -> str:
    for op in ("++", "--"):
        if word.startswith(op):
            return word[2:]
        if word.endswith(op):
            return word[:-2]
    return ""


def _arith_target(raw: list[str], i: int) -> bool:
    return (i == 0 or raw[i - 1].endswith(",")) and i + 1 < len(raw) and raw[i + 1] in _ARITH


def _parts(word: str, printf: bool) -> tuple[str, str, str, bool, bool]:
    stepped = "" if "=" in word else _unstep(word)
    name, eq, value = (stepped or word).partition("=")
    if printf:
        name = name.removeprefix("-v")
    return name.removesuffix("+").partition("[")[0], eq, value, name.endswith("+"), bool(stepped)


def _settings(raw: list[str], words: list[str], result: dict[str, str]) -> None:
    if _unknown_command(words):
        result[_GLOBAL] = "$"
    bare = _sets_names(raw, words)
    printf = bool(words) and basename(words[0]) == "printf"
    for i, word in enumerate(raw):
        name, eq, value, appended, stepped = _parts(word, printf)
        if name not in _CONFIG and not name.startswith(("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")):
            continue
        if not eq and not (bare or stepped or _arith_target(raw, i)):
            continue
        if not _dynamic(result.get(name, "")):
            result[name] = "$" + name + value if appended or not eq else value


def _texts(prefix: dict, words: list[str]):
    for key in (" split", " shell"):
        if prefix.get(key):
            yield prefix[key], False
    if not words:
        return
    command = basename(words[0])
    if command == "eval":
        yield " ".join(words[1:]), True
    if command == "trap":
        yield next((arg for arg in words[1:] if not arg.startswith("-")), ""), True


def config_exports(toks: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    pending = segments(toks)[::-1]
    while pending:
        raw, _ = split_redirects(strip_keywords(pending.pop()))
        prefix, words = strip_prefix(raw)
        _settings(raw, words, result)
        for text, reparsed in _texts(prefix, words):
            if text == SHELL_STDIN and text not in raw:
                continue
            if reparsed and _dynamic(text):
                result[_GLOBAL] = "$"
            try:
                pending.extend(reversed(segments(tokens(text))))
            except ValueError:
                result[_GLOBAL] = "$"
    return result

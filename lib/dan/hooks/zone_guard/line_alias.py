from dan.hooks.zone_guard.config_words import config_words
from dan.hooks.zone_guard.line_folder import line_folder
from dan.hooks.zone_guard.zone_ref_config import zone_ref_config

_OTHER_FILE = {"--file", "f", "--global", "--system"}


def _names_other_file(rest, name):
    key = max(i for i, word in enumerate(rest) if word[6:] == name)
    return bool(config_words(rest[:key])[0] & _OTHER_FILE)


def line_alias(ctx, words: list[str], given: list[str], envs: dict[str, str],
               folder: str | None) -> tuple[str, str] | None:
    alias = zone_ref_config(words[1:]) if words[:1] == ["config"] else None
    if alias:
        where = None if _names_other_file(words[1:], alias[0]) else line_folder(given, envs, folder)
        ctx.state._SET_ON_LINE.setdefault(alias[0].lower(), {})[where] = alias[1]
    return alias

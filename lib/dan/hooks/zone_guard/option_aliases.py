import re
import shlex

INCLUDE_KEYS = ("include.", "includeif.")
ALIAS_KEYS = ("alias.", *INCLUDE_KEYS, "remote.")
CONFIG_POINTERS = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG", "HOME", "XDG_CONFIG_HOME")


def sets_alias(option: str, name: str) -> bool:
    return option.removeprefix("--config-env=").rpartition("=")[0].lower() == f"alias.{name.lower()}"


def _numbered(envs):
    indices = [name.removeprefix("GIT_CONFIG_KEY_") for name in envs if re.fullmatch(r"GIT_CONFIG_KEY_[0-9]+", name)]
    count = envs.get("GIT_CONFIG_COUNT", "0").lstrip(" \t\n\r\v\f").removeprefix("+")
    readable = re.fullmatch(r"[0-9]+", count)
    count = count.lstrip("0") or "0"
    for index in sorted(indices, key=lambda n: (len(n), n)):
        source = f"GIT_CONFIG_KEY_{index}"
        key = envs[source]
        if key.lower().startswith(INCLUDE_KEYS):
            yield key, None, source
        elif index == "0" or not index.startswith("0"):
            if not readable:
                yield key, None, "GIT_CONFIG_COUNT"
            elif (len(index), index) < (len(count), count):
                value = f"GIT_CONFIG_VALUE_{index}"
                yield key, envs.get(value), value


def _environment(envs):
    yield from _numbered(envs)
    try:
        parameters = shlex.split(envs.get("GIT_CONFIG_PARAMETERS", ""))
    except ValueError:
        return
    for parameter in parameters:
        key, _, value = parameter.partition("=")
        yield key, value, "GIT_CONFIG_PARAMETERS"


def _options(given):
    for k, word in enumerate(given):
        if word in ("-c", "--config-env") and k + 1 < len(given):
            yield word, given[k + 1], f"{word} {given[k + 1]}"
        elif word.startswith("--config-env="):
            yield "--config-env", word.removeprefix("--config-env="), word
        elif word.startswith("-c") and len(word) > 2:
            yield "-c", word[2:], word


def config_includes(given: list[str], envs: dict[str, str]) -> list[str]:
    found = [f"{source}={key}" for key, _, source in _environment(envs) if key.lower().startswith(INCLUDE_KEYS)]
    return found + [option for _, spec, option in _options(given) if spec.lower().startswith(INCLUDE_KEYS)]


def _aliases(given, envs, argv_only):
    if not argv_only:
        for key, value, source in _environment(envs):
            if key.lower().startswith("alias."):
                yield key, value, f"{key}={source}"
    for word, spec, _ in _options(given):
        if word == "-c":
            key, _, value = spec.partition("=")
            yield key, value, None
        else:
            key, _, var = spec.rpartition("=")
            yield key, envs.get(var), f"--config-env={spec}"


def option_aliases(given: list[str], envs: dict[str, str], *, argv_only: bool = False,
                   after_include: bool = False) -> tuple[dict[str, str], list[str]]:
    """Apply numbered config, parameters and argv in order. Expansion options add only argv entries."""
    aliases, unknown = {}, []
    for key, value, source in _aliases(given, envs, argv_only):
        key = key.lower()
        if after_include and key.startswith(INCLUDE_KEYS):
            aliases.clear()
        if source and (value is None or "$" in value or "`" in value):
            if key.startswith(ALIAS_KEYS):
                unknown.append(source)
        elif key.startswith("alias."):
            aliases[key[6:]] = value
    return aliases, unknown

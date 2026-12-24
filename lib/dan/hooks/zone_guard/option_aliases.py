from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.environment_config import INCLUDE_KEYS, environment_config

ALIAS_KEYS = ("alias.", *INCLUDE_KEYS, "remote.")
CONFIG_POINTERS = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG", "HOME", "XDG_CONFIG_HOME")


def _aliases(given, envs, argv_only):
    if not argv_only:
        for key, value, source in environment_config(envs):
            if key.lower().startswith("alias."):
                yield key, value, f"{key}={source}"
    for word, spec, _ in command_config(given):
        if word == "-c":
            key, _, value = spec.partition("=")
            yield key, value, None
        else:
            key, _, var = spec.rpartition("=")
            yield key, envs.get(var), f"--config-env={spec}"


def option_aliases(given: list[str], envs: dict[str, str], *, argv_only: bool = False,
                   after_include: bool = False) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """Apply numbered config, parameters and argv in order. Expansion options add only argv entries.
    Each unread option comes with its lowercased key, as (key, option)."""
    aliases, unknown = {}, []
    for key, value, source in _aliases(given, envs, argv_only):
        key = key.lower()
        if after_include and key.startswith(INCLUDE_KEYS):
            aliases.clear()
        if source and (value is None or "$" in value or "`" in value):
            if key.startswith(ALIAS_KEYS):
                unknown.append((key, source))
        elif key.startswith("alias."):
            aliases[key[6:]] = value
    return aliases, unknown

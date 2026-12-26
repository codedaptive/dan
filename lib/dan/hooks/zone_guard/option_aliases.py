from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.environment_config import INCLUDE_KEYS, environment_config
from dan.hooks.zone_guard.unread_option import UnreadOption
from dan.hooks.zone_guard.unread_value import unread_value

ALIAS_KEYS = ("alias.", *INCLUDE_KEYS, "remote.")
CONFIG_POINTERS = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG", "HOME", "XDG_CONFIG_HOME")


def _aliases(given, envs, argv_only):
    if not argv_only:
        for key, value, source in environment_config(envs):
            if key.lower().startswith("alias."):
                yield key, value, UnreadOption(key.lower(), f"{key}={source}", source, True)
    for word, spec, _ in command_config(given):
        if word == "-c":
            key, _, value = spec.partition("=")
            yield key, value, None
        else:
            key, _, var = spec.rpartition("=")
            yield key, envs.get(var), UnreadOption(key.lower(), f"--config-env={spec}", var, False)


def option_aliases(given: list[str], envs: dict[str, str], *, argv_only: bool = False,
                   after_include: bool = False) -> tuple[dict[str, str], list[UnreadOption]]:
    """Apply numbered config, parameters and argv in order. Expansion options add only argv entries.
    A setting whose value cannot be read is returned as an UnreadOption."""
    aliases, unknown = {}, []
    for key, value, unread in _aliases(given, envs, argv_only):
        key = key.lower()
        if after_include and key.startswith(INCLUDE_KEYS):
            aliases.clear()
        if unread and unread_value(value):
            if key.startswith(ALIAS_KEYS):
                unknown.append(unread)
        elif key.startswith("alias."):
            aliases[key[6:]] = value
    return aliases, unknown

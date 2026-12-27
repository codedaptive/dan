from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.environment_config import INCLUDE_KEYS, environment_config
from dan.hooks.zone_guard.unread_option import UnreadOption
from dan.hooks.zone_guard.unread_value import unread_value

ALIAS_KEYS = ("alias.", *INCLUDE_KEYS, "remote.")
CONFIG_POINTERS = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG", "HOME", "XDG_CONFIG_HOME")


def _config_env(spec, envs):
    key, _, var = spec.rpartition("=")
    value = envs.get(var)
    if unread_value(key) or (key.lower().startswith(ALIAS_KEYS) and unread_value(value)):
        return key, value, UnreadOption(key.lower(), f"--config-env={spec}", var, False)
    return key, value, None


def _config_option(spec, option):
    key, _, value = spec.partition("=")
    if unread_value(key) or (key.lower().startswith("alias.") and unread_value(value)):
        return key, value, UnreadOption(key.lower(), option, "", False)
    return key, value, None


def _aliases(given, envs, argv_only):
    if not argv_only:
        for key, value, source in environment_config(envs):
            if key.lower().startswith("alias."):
                yield key, value, (UnreadOption(key.lower(), f"{key}={source}", source, True)
                                   if unread_value(value) else None)
    for word, spec, option in command_config(given):
        if word == "-c":
            yield _config_option(spec, option)
        else:
            yield _config_env(spec, envs)


def option_aliases(given: list[str], envs: dict[str, str], *, argv_only: bool = False,
                   after_include: bool = False) -> tuple[dict[str, str], list[UnreadOption]]:
    """Apply numbered config, parameters and argv in order. Expansion options add only argv entries.
    Return unreadable command-line keys and unreadable config values from variables as UnreadOptions."""
    aliases, unknown = {}, []
    for key, value, unread in _aliases(given, envs, argv_only):
        key = key.lower()
        if after_include and key.startswith(INCLUDE_KEYS):
            aliases.clear()
        if unread:
            unknown.append(unread)
        elif key.startswith("alias."):
            aliases[key[6:]] = value
    return aliases, unknown

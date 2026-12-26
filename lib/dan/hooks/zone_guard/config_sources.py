from dan.hooks.zone_guard.config_includes import config_includes
from dan.hooks.zone_guard.option_aliases import CONFIG_POINTERS


def config_sources(given: list[str], envs: dict[str, str]) -> list[str]:
    return config_includes(given, envs) + [key for key in CONFIG_POINTERS if key in envs]

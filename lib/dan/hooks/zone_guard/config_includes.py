from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.environment_config import INCLUDE_KEYS, environment_config


def config_includes(given: list[str], envs: dict[str, str]) -> list[str]:
    found = [f"{source}={key}" for key, _, source in environment_config(envs) if key.lower().startswith(INCLUDE_KEYS)]
    return found + [option for _, spec, option in command_config(given) if spec.lower().startswith(INCLUDE_KEYS)]

from dan.hooks.zone_guard.command_config import command_config


def has_config_option(words: list[str]) -> bool:
    """Whether one of `words` is git's -c or --config-env option with its value."""
    return any(command_config(words))

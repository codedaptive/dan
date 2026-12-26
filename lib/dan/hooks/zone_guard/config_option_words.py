from dan.hooks.zone_guard.command_config import command_config


def config_option_words(options: list[str]) -> list[str]:
    return [part for word, spec, _ in command_config(options) for part in (word, spec)]

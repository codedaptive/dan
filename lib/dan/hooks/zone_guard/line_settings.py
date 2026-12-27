from collections.abc import Iterator

from dan.hooks.zone_guard.command_config import command_config
from dan.hooks.zone_guard.environment_config import environment_config
from dan.hooks.zone_guard.unread_value import unread_value


def line_settings(options: list[str], envs: dict[str, str], *,
                  argv_only: bool = False) -> Iterator[tuple[str, str | None, str]]:
    """Each config setting a git line makes as (key, value, source), in the order git applies them: the pairs of the
    variables `envs` (left out with argv_only), then the -c and --config-env options among `options`. The value is
    None when the guard cannot read the variable holding it; the source is that variable, or the option as written."""
    if not argv_only:
        for key, value, source in environment_config(envs):
            yield key, None if unread_value(value) else value, source
    for word, spec, option in command_config(options):
        if word == "-c":
            key, _, value = spec.partition("=")
            yield key, value, option
        else:
            key, _, variable = spec.rpartition("=")
            value = envs.get(variable)
            yield key, None if unread_value(value) else value, option

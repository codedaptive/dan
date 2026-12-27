from dan.hooks.zone_guard.unread_value import unread_value
from dan.hooks.zone_guard.unreadable_parameters import unreadable_parameters


def unread_parameters(envs: dict[str, str]) -> bool:
    """Whether GIT_CONFIG_PARAMETERS is set to a value the guard cannot read or git cannot split."""
    return unreadable_parameters(envs) or unread_value(envs.get("GIT_CONFIG_PARAMETERS", ""))

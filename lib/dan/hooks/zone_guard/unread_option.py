from typing import NamedTuple


class UnreadOption(NamedTuple):
    """A config setting whose value the guard cannot read: its lowercased key, the setting as a refusal names it, the
    variable its value comes from, and whether git reads it from the environment (numbered config or
    GIT_CONFIG_PARAMETERS) rather than from a --config-env option."""

    key: str
    option: str
    variable: str
    from_environment: bool

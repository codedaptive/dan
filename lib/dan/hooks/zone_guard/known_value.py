from collections.abc import Mapping

from dan.hooks.words.shell_value import shell_value
from dan.hooks.zone_guard.mktemp_value import mktemp_value


def known_value(name: str, value: str, variables: Mapping[str, str], typed: str) -> str | None:
    """The value `value` gives `name`, from `variables` (shell_value) or as mktemp's new folder on the line `typed`
    (mktemp_value); None when neither can know it."""
    known = shell_value(value, variables)
    return mktemp_value(name, value, typed, variables) if known is None else known

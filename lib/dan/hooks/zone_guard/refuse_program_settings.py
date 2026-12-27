from collections.abc import Iterable

from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.is_program_key import is_program_key


def refuse_program_settings(settings: Iterable[tuple[str, str | None, str]], command: str, why: str) -> None:
    """Refuses the first of `settings` (line_settings) whose key makes git run a program, naming it as the option
    written or as VARIABLE=key; `why` ends the refusal of `command`."""
    for key, _, source in settings:
        if is_program_key(key):
            label = source if source.startswith("-") else f"{source.replace('_VALUE_', '_KEY_')}={key}"
            deny(f"{GIT_ROUTE}{command} with `{label}`: the key makes git run a program, {why}")

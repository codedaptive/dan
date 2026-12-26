import re

from dan.hooks.zone_guard.program_key import PROGRAM_KEYS
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites


def is_program_key(key: str) -> bool:
    return shell_rewrites(key) or bool(re.fullmatch(PROGRAM_KEYS, key.strip(), re.IGNORECASE))

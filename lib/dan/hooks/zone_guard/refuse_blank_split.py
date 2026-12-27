import os
import re

from dan.hooks.words.shell_lines import SHELL_LINES
from dan.hooks.zone_guard.refuse_environment_program_keys import refuse_environment_program_keys


def refuse_blank_split(ctx, prefix: list[str], envs: dict[str, str]) -> None:
    """Judges the config pairs in `envs` for a runner that runs no line the guard reads (a shell running a script
    file, ionice -p), whose words are `prefix`: the refusal names the shell among them, else the first program."""
    names = (os.path.basename(w) for w in prefix if not re.match(r"[A-Za-z_]\w*\+?=", w, re.ASCII))
    refuse_environment_program_keys(ctx, max(names, key=SHELL_LINES.__contains__, default="sh"), envs)

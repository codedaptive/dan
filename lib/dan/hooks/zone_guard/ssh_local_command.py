import errno
import re
from pathlib import Path

from dan.hooks.words.wrapper_options import wrapper_options


def _runs_local(value: str) -> bool:
    key, *criteria = re.split(r"[=\s]+", value.strip().lower())
    if key in ("localcommand", "proxycommand", "knownhostscommand", "include"):
        return True
    return key == "match" and any(word in ("exec", "!exec") for word in criteria)


def _local_options(words: list[str]) -> bool:
    options, i = [], 1
    while i < len(words):
        i, _ = wrapper_options(words, i, "BbcDEeFIiJLlmOoPpQRSWw", every=options)
        i += 1
        if i >= len(words) or not words[i].startswith("-"):
            break
    return any(letter == "F" or (letter == "o" and _runs_local(value)) for letter, value in options)


def ssh_local_command(ctx, cmd: str, words: list[str], *, fed: bool) -> bool:
    if cmd != "ssh":
        return False
    if _local_options(words):
        return True
    if not fed:
        return False
    config = Path(ctx.HOME) / ".ssh" / "config"
    try:
        return any(_runs_local(line) for line in ctx.ports.files.lines(config, errors="replace"))
    except OSError as error:
        return error.errno != errno.ENOENT

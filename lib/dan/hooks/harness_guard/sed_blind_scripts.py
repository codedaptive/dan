import os
import re

from dan.hooks.harness_guard.command_start import command_start
from dan.hooks.harness_guard.literal_text import literal_text
from dan.hooks.harness_guard.unknown import unknown

# sed's write-file (`w`, `W`) and execute (`e`) command letters. Any such letter counts, wherever it sits in the
# script and whatever follows it (`w$F`, a letter delimiter as in `sxaxbxw$F`): the guard does not parse sed's
# commands, so this can only over-refuse (`s/a/$NEW/` holds a `W`).
_WRITE_OR_RUN = re.compile(r"[wWe]")


def sed_blind_scripts(plain: list[str], scripts: set[int]) -> list[str]:
    """The script words (the indexes `scripts`, edit_script) of the sed that `plain` runs (its command word after any
    leading shell keywords, command_start) that may write or run what the guard cannot read: each holding a `w`, `W`
    or `e` letter anywhere (_WRITE_OR_RUN) and a `$` or backtick, quoted or not (unknown, on its real characters),
    since the file or command it names is not parsed out of the script and placed. Each is given in its real
    characters, which unknown() reads as unknown, so the caller refuses it. [] for any other program."""
    start = command_start(plain)
    if start == len(plain) or os.path.basename(plain[start]) != "sed":
        return []
    real = (literal_text(plain[i]) for i in sorted(scripts))
    return [word for word in real if _WRITE_OR_RUN.search(word) and unknown(word)]

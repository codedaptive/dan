import os
import re

from harness_guard.command_start import command_start
from harness_guard.literal_text import literal_text
from harness_guard.unknown import unknown

# sed's write-file (`w`, `W`) and execute (`e`) command letters, and the `s` flags that may stand between an `s`
# command's closing delimiter and its `w` or `e` flag (`s/a/b/gw f`), or a line number before a command (`1w f`).
_WRITE_OR_RUN = re.compile(r"[wWe]")
_FLAGS = "gpiIMm0123456789"


def sed_blind_scripts(plain: list[str], scripts: set[int]) -> list[str]:
    """The script words (the indexes `scripts`, edit_script) of the sed that `plain` runs (its command word after any
    leading shell keywords, command_start) that may write or run what the guard cannot read: each holding a `w`, `W`
    or `e` at a command position (_command_letter) and a `$` or backtick, quoted or not (unknown, on its real
    characters), since the file or command it names is not parsed out of the script and placed. Each is given in its
    real characters, which unknown() reads as unknown, so the caller refuses it. [] for any other program."""
    start = command_start(plain)
    if start == len(plain) or os.path.basename(plain[start]) != "sed":
        return []
    real = (literal_text(plain[i]) for i in sorted(scripts))
    return [word for word in real if unknown(word) and _command_letter(word)]


def _command_letter(script):
    """Whether a `w`, `W` or `e` in `script` may be a sed command or an `s` flag: what comes before it, its trailing
    blanks, then `s` flags or a line number (_FLAGS), then blanks taken off, is empty or ends in a character that is
    no letter, digit or `_` (`;`, a newline, `{`, `}`, `!`, `$`, `,` or a delimiter closing an address or an `s`).
    A letter inside a word (`$NEW`, `new`) is text. Any other place counts, so a doubtful one is judged strictly."""
    for m in _WRITE_OR_RUN.finditer(script):
        before = script[:m.start()].rstrip(" \t").rstrip(_FLAGS).rstrip(" \t")
        if not before or not (before[-1].isalnum() or before[-1] == "_"):
            return True
    return False

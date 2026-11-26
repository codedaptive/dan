"""Where folder_step is in a compound shell command; folder_step.py, part_folders.py and harness_guard/bash_target.py
use it."""
import sys
from typing import NamedTuple

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout


class FolderState(NamedTuple):
    """What folder_step carries from one part to the next; `FolderState(cwd)` starts a command in `cwd`.
    folder: where the next part runs; start: where its and-or list started (set when the list starts);
    before: the separator before it; held: X of a `cd X ||` while the parts that run only if it failed are judged;
    failed: the operator after that cd whose parts run only if it failed (`||`, or `&&` after a negated cd)."""
    folder: str
    start: str | None = None
    before: str = ";"
    held: str | None = None
    failed: str = "||"

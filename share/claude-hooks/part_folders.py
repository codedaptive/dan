"""The folder each part of a compound shell command runs in, following its `cd`s; harness_guard/line_target.py uses
it."""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from folder_state import FolderState
from folder_step import folder_step


def part_folders(parts, cwd, home, resolve, variables):
    """Each (seg, words, sep) of `parts`, `sep` the separator after the part, as (seg, words, folder): the folder it
    runs in, from `cwd`, each cd followed as folder_step says, with `home` for a bare cd, the caller's
    `resolve(path, cwd)`, and its $NAME and ${NAME} expanded from the mapping `variables`, read as each cd is reached,
    so names the caller adds while judging earlier parts count."""
    state = FolderState(cwd)
    for seg, words, sep in parts:
        folder, state = folder_step(state, words, sep, home, resolve, variables)
        yield seg, words, folder

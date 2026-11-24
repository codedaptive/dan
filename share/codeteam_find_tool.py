"""find_tool: where a command-line tool lives, looked up on PATH and then in the local bin dir (~/.local/bin)."""
import os
import shutil


def find_tool(name: str) -> tuple[str | None, tuple[str, str]]:
    """(path, places) for the tool: path is its first hit on this process's PATH, else in ~/.local/bin (expanded),
    else None; places is ("PATH", <that local bin dir>), the two places to look, for the caller's refusal text
    (e.g. f"not on {places[0]} nor in {places[1]}").

    Never raises. expanduser leaves "~" as it is when no home is known, where Path.home() would raise. The local
    dir is searched only when it expands to an absolute path: with no known home it stays "~/.local/bin", and a
    relative dir would be searched under the current folder."""
    local_bin = os.path.expanduser("~/.local/bin")
    path = shutil.which(name)
    if path is None and os.path.isabs(local_bin):
        path = shutil.which(name, path=local_bin)
    return path, ("PATH", local_bin)

"""find_tool: where a command-line tool lives, looked up on PATH and then in the local bin dir (~/.local/bin), the
local dir only when it expands to an absolute path."""
import os
import shutil


def find_tool(name: str) -> tuple[str | None, tuple[str, str]]:
    """(path, places) for the tool: path is its first hit on this process's PATH, else in ~/.local/bin (expanded),
    else None; places is ("PATH", <second place>), the two places to look, for the caller's refusal text
    (e.g. f"not on {places[0]} nor in {places[1]}").

    Never raises. expanduser leaves "~" as it is when no home is known, where Path.home() would raise. The local
    dir is searched only when it expands to an absolute path, since a relative dir would be searched under the
    current folder. The second place is that expanded dir whenever it is absolute (it is searched only when PATH has
    no hit), and "~/.local/bin (not searched: no home known)" when it is not (a relative home gives the same text)."""
    local_bin = os.path.expanduser("~/.local/bin")
    if not os.path.isabs(local_bin):
        return shutil.which(name), ("PATH", "~/.local/bin (not searched: no home known)")
    return shutil.which(name) or shutil.which(name, path=local_bin), ("PATH", local_bin)

"""The body of bin/codeteam-land, cut into files that run in the entry's own namespace.

bin/codeteam-land keeps its usage text and every import line, then calls `load(globals())`. load runs each file below,
folder by folder in ORDER and file by file in the folder's own ORDER, with `exec` into that one namespace. So every
function and class is defined exactly as it was when the script was one file: its `__globals__` is the entry's, its
`__module__` and `HERE` are the entry's, and the definitions run in the original order, except that `_line_end` is
defined before `_block_end` (annotations and decorators evaluate as they did). A patch on the loaded script (`cl.foo =
fake`, `patch.object(cl, ...)`, or a write into `cl.prepare.__globals__`) reaches every caller, and the lanes that load
the script by path read the same names off it.

Not taken: real modules re-exported with `from x import *` (a patch on the script would stop reaching callers in
the other modules, and tests would pass while testing nothing); and the `host.<name>` rewrite land_v55 uses (every
name reference in the moved code would change, and `__globals__`, which tests patch, would no longer be the
script's).

Each folder's `__init__.py` holds only `ORDER`, its file stems in load order, so a later split edits only its own
folder's list. `dont_inherit=True` keeps any `__future__` flag of this loader out of the moved code. Tracebacks
name the core file a function came from.
"""
from pathlib import Path

ORDER = (
    "shared",
    "reach",
    "comment_only",
    "interface_changes",
    "api_delta",
    "wo_trees",
    "queue",
    "landing",
    "review",
    "docs_pass",
    "recheck",
    "validation",
    "v2_move",
    "runners",
    "hook",
    "main",
)


def load(namespace: dict) -> None:
    """Run every core file, in order, in `namespace` (bin/codeteam-land's globals())."""
    root = Path(__file__).parent
    for folder in ORDER:
        listing: dict = {}
        exec((root / folder / "__init__.py").read_text(encoding="utf-8"), listing)
        for stem in listing["ORDER"]:
            path = root / folder / f"{stem}.py"
            exec(compile(path.read_text(encoding="utf-8"), str(path), "exec", dont_inherit=True), namespace)

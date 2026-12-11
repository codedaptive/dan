"""landing_work_orders: the work orders a live land names, from a process listing."""
from pathlib import Path


def landing_work_orders(listing, manifest):
    """The names a live `codeteam-land <manifest> land` process gives (its work order, each --with member and any other
    argument), from a process listing of one command line per line (`ps -axo command=`). A line counts only when its
    program is codeteam-land, run directly or by a Python: a shell wrapper, or a session whose prompt quotes the
    command, is not the land. The manifest is matched by file name, so a relative path given to the land still counts."""
    want = Path(manifest).name
    names = set()
    for line in listing.splitlines():
        words = line.split()
        at = next((i for i, w in enumerate(words[:2]) if Path(w).name == "codeteam-land"), None)
        if at is None or (at == 1 and "python" not in Path(words[0]).name.lower()):
            continue
        if len(words) < at + 3 or words[at + 2] != "land" or Path(words[at + 1]).name != want:
            continue
        for w in words[at + 3:]:
            if w.startswith("-"):
                if "=" in w:
                    names.add(w.split("=", 1)[1])
            else:
                names.add(w)
    return names

import json


def queued_trees(ports, q):
    """The work order trees with a queued or running build in the build queue at q."""
    busy = set()
    for f in ports.files.glob(q, "*.json"):
        try:
            j = json.loads(ports.files.read_text(f))
        except (OSError, ValueError):
            continue
        if j.get("state") in ("queued", "running") and j.get("worktree"):
            busy.add(str(ports.files.resolve(j["worktree"])))
    return busy

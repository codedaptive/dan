"""zone-tool grant: one more whole run of a key in a request worktree."""
import os
from pathlib import Path

from zone_tool._guards_load_strict import _guards_load_strict
from zone_tool.guards_write_back import guards_write_back
from zone_tool.now import now
from zone_tool.usage_error import usage_error


def cmd_grant(args):
    """zone-tool grant <worktree> <key> --reason TEXT: one more whole run of <key> in that request worktree
    (the coordinator's call; logged in the worktree's guard file and printed by test-status)."""
    if len(args) < 4 or "--reason" not in args:
        usage_error("usage: zone-tool grant <worktree> <key> --reason TEXT")
    i = args.index("--reason")
    wt, key, reason = Path(args[0]).resolve(), " ".join(args[1:i]), " ".join(args[i + 1:])
    if not reason.strip():
        usage_error("zone-tool grant: say why")
    key = " ".join(key.split())
    g = _guards_load_strict(wt)
    g["grants"][key] = int(g["grants"].get(key, 0)) + 1
    g["log"].append({"time": now().isoformat(timespec="seconds"), "key": key, "reason": reason,
                     "by": os.environ.get("CODETEAM_SESSION") or "?"})
    guards_write_back(wt, g)
    print(f"granted one more whole run of {key} in {wt}: {reason}")
    return 0

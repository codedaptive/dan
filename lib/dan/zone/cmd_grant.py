"""zone-tool grant: one more whole run of a counted key in a request worktree, logged in its guard file."""
import sys

from dan.paths.env_name import env_name
from dan.zone.ports import local_time
from dan.zone._guards_load_strict import _guards_load_strict
from dan.zone.constants import COULD_NOT_RUN
from dan.zone.grant_key import grant_key
from dan.zone.guards_write_back import guards_write_back
from dan.zone.key_short import key_short
from dan.zone.usage_error import usage_error


def _unmatched(g, words, wt, matches):
    """Name what the words missed and exit 2 with the guard file unchanged. Several matches are listed by full key,
    since keys that differ only in owns= share a short form; no match lists every counted key by short form."""
    shown = " ".join(words)
    if matches:
        usage_error("\n".join([f"zone-tool grant: {len(matches)} counted whole-run keys match {shown} in {wt}; "
                               "name one by its full key:", *[f"  {k}" for k in matches]]))
    listed = [f"  {key_short(k)}" for k in g["whole"]] or ["  (none)"]
    usage_error("\n".join([f"zone-tool grant: no counted whole-run key matches {shown} in {wt}",
                           "counted whole-run keys:", *listed]))


def cmd_grant(args, *, ports):
    """zone-tool grant <worktree> <DIR> [group=G] [test-group=G] [cmd=H] [env:NAME=V] --reason TEXT: one more whole
    run of the counted key those words name (grant_key) in that request worktree (the coordinator's call; logged in
    the worktree's guard file). A full key starting with `one`, or a review grant `review <unit>`, is
    granted as given."""
    if len(args) < 4 or "--reason" not in args:
        usage_error("usage: zone-tool grant <worktree> <DIR> [group=G] [test-group=G] [cmd=H] [env:NAME=V] "
                    "--reason TEXT")
    i = args.index("--reason")
    wt, words, reason = ports.files.resolve(ports.cwd / args[0]), " ".join(args[1:i]).split(), " ".join(args[i + 1:])
    if not reason.strip():
        usage_error("zone-tool grant: say why")
    g = _guards_load_strict(wt, ports=ports)
    key, matches = grant_key(list(g["whole"]), words, wt, ports=ports)
    if key is None:
        _unmatched(g, words, wt, matches)
    g["grants"][key] = int(g["grants"].get(key, 0)) + 1
    g["log"].append({"time": local_time(ports.clock).isoformat(timespec="seconds"), "key": key, "reason": reason,
                     "by": ports.env.get(env_name("CODETEAM_SESSION")) or "?"})
    if not guards_write_back(wt, g, ports=ports):
        print(f"zone-tool grant: guard lock held past its deadline; no grant recorded in {wt}", file=sys.stderr)
        return COULD_NOT_RUN
    shown = f"whole run of {key_short(key)}" if key.startswith("one ") else key
    print(f"granted one more {shown} in {wt}: {reason}")
    return 0

"""zone-tool ledger: list, add, stage, close or put first a lane's open requests."""
import datetime as dt
import sys

from dan.zone.exclude_ledger import LEDGER_CLOSED
from dan.zone.ledger_root import ledger_root
from dan.zone.read_ledger_lines import read_ledger_lines
from dan.zone.write_ledger import write_ledger


def cmd_ledger(args, *, ports):
    root = ledger_root(ports=ports)
    rows, others = read_ledger_lines(root, ports=ports)
    if not args:
        for r in rows:
            print(" · ".join(r))
        return 0
    op, rest = args[0], args[1:]
    names = [r[0] for r in rows]
    if op == "add" and len(rest) == 1:
        if rest[0] in names:
            sys.exit(f"ledger: {rest[0]} is already open")
        rows.append([rest[0], "queued", "-"])
    elif op == "stage" and len(rest) in (2, 3):
        if rest[0] not in names:
            sys.exit(f"ledger: {rest[0]} is not open")
        for r in rows:
            if r[0] == rest[0]:
                r[1] = rest[1]
                # A tree of `-` adds nothing: the column stays as it is.
                if len(rest) == 3 and rest[2] != "-":
                    # Every worktree cut for the request accumulates here (leads, rework
                    # leads, gauntlet sides): push-up removes them all once it is accepted.
                    have = [w for w in r[2].split(",") if w and w != "-"]
                    r[2] = ",".join(have + [rest[2]] if rest[2] not in have else have)
    elif op == "close" and len(rest) == 1:
        if rest[0] not in names:
            sys.exit(f"ledger: {rest[0]} is not open")
        closed = [r for r in rows if r[0] == rest[0]]
        rows = [r for r in rows if r[0] != rest[0]]
        # Kept so push-up can remove the request's worktrees once its squash is on exchange.
        for n, _, w in closed:
            stamp = dt.datetime.fromtimestamp(ports.clock.now()).isoformat(timespec="minutes")
            ports.files.append(root / LEDGER_CLOSED, f"{n} · {w} · {stamp}\n")
    elif op == "first" and len(rest) == 1:
        rows.sort(key=lambda r: r[0] != rest[0])
    else:
        sys.exit("usage: zone-tool ledger [add <name> | stage <name> <stage> [worktree] | close <name> | first <name>]")
    write_ledger(root, rows, others, ports=ports)
    return 0

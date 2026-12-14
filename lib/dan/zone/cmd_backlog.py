"""zone-tool backlog: one line naming the lane's active request and its backlog."""
from dan.zone.ledger_root import ledger_root
from dan.zone.read_ledger import read_ledger


def cmd_backlog(args, *, ports):
    root = ledger_root(ports=ports)
    zone = args[0] if args else root.name
    rows = read_ledger(root, ports=ports)
    if not rows:
        print(f"{zone}: idle. backlog: none")
        return 0
    active = next((r for r in rows if r[1] != "queued"), rows[0])
    rest = [r[0] for r in rows if r is not active]
    print(f"{zone}: now {active[0]} (stage: {active[1]}, ~ETA). backlog: {', '.join(rest) or 'none'}")
    return 0

from dan.landing.landing.workspace import Lock
from dan.landing.recheck.journal import write_recheck_rows, read_recheck
from dan.ports.landing import LandingPorts


def mark_unproven(team, batch: list[dict], *, ports: LandingPorts) -> None:
    with Lock(ports, team):
        rows = read_recheck(team, ports=ports)
        start = 0
        for row in batch:
            index = rows.index(row, start)
            rows[index]["unproven"] = row.get("unproven", 0) + 1
            start = index + 1
        write_recheck_rows(team, rows, ports=ports)

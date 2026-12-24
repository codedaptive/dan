import json

from dan.landing.landing.workspace import Lock
from dan.landing.review.features import after_landing
from dan.landing.review.records import landed_rec
from dan.landing.shared.commands import now
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts


def pending_recheck(rows: list[dict]) -> int | None:
    return next((i for i, row in enumerate(rows) if "done" not in row), None)


def read_recheck(team, *, ports: LandingPorts) -> list[dict]:
    path = team.dir / "recheck.jsonl"
    rows = []
    for line in ports.files.read_text(path).splitlines() if ports.files.exists(path) else []:
        try:
            rows.append(json.loads(line))
        except ValueError:
            rows.append({"bad": line, "done": "unreadable"})
    return rows


def _mark_recheck_done_unlocked(team, index: int, when: str, *, ports: LandingPorts, result_ids=None) -> None:
    """Write completion while the caller holds Lock(team), preserving rows appended by landing."""
    rows = read_recheck(team, ports=ports)
    rows[index]["done"] = when
    if result_ids is not None:
        rows[index]["result_ids"] = result_ids
    write_recheck_rows(team, rows, ports=ports)


def write_recheck_rows(team, rows, *, ports: LandingPorts):
    """Publish the locked journal in one rename, retaining the runner's temporary name."""
    path = team.dir / "recheck.jsonl"
    tmp = path.with_name(f".{path.name}.tmp")
    ports.files.write_text(tmp, "".join(json.dumps(row) + "\n" for row in rows))
    ports.files.move_atomic(tmp, path)


def mark_recheck_done(team, index: int, when: str, *, ports: LandingPorts) -> None:
    with Lock(ports, team):
        _mark_recheck_done_unlocked(team, index, when, ports=ports)


def recheck_checkout_notice(team, row: dict, result: dict, *, ports: LandingPorts) -> bool:
    """Record a recheck's first failed checkout on the row it is given (the batch's newest) and tell the orchestrator,
    naming every work order of the result's "set"; False when it was told already."""
    with Lock(ports, team):
        rows = read_recheck(team, ports=ports)
        if row not in rows:
            return False
        current = rows[rows.index(row)]
        if "checkout_failed" in current:
            return False
        current["checkout_failed"] = result["time"]
        write_recheck_rows(team, rows, ports=ports)
    team.notify(seat_recipient(team.m, "orc"), "NOTE",
                f"Recheck checkout failed at M {row['M'][:10]} for work orders "
                f"{', '.join(result['set'])}: {' '.join(result['error'].splitlines())}; "
                "the recheck stays pending and is tried again each poll until the checkout works (git's error above "
                "names the cause)" + ("." if team.v55 else "; Stage 6 waits for it."))
    return True


def complete_recheck(team, row: dict, when: str, *, ports: LandingPorts, result_ids=None) -> None:
    try:
        with Lock(ports, team):
            _mark_recheck_done_unlocked(team, read_recheck(team, ports=ports).index(row), when, ports=ports, result_ids=result_ids)
            if not row.get("move"):
                # Landing already closed --fixes; register the set for Nagatha only once its recheck is settled.
                after_landing(team, [{key: value for key, value in landed_rec(team, wo, ports=ports).items() if key != "fixes"}
                                     for wo in row.get("set") or [row["wo"]]], ports=ports)
    except Exception as ex:
        team.log({"time": now(ports), "wos": [row["wo"]], "recheck_bookkeeping_error": f"{type(ex).__name__}: {ex}"})

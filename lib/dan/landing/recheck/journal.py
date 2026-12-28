import json
from contextlib import ExitStack

from dan.landing.landing.lock_refused import LockRefused
from dan.landing.landing.workspace import Lock
from dan.landing.review.features import after_landing
from dan.landing.review.records import landed_rec
from dan.landing.shared.commands import now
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


def _mark_done(row: dict, when: str, result_ids=None) -> None:
    row["done"] = when
    if result_ids is not None:
        row["result_ids"] = result_ids


def _mark_recheck_done_unlocked(team, index: int, when: str, *, ports: LandingPorts) -> None:
    """Write completion while the caller holds Lock(team), preserving rows appended by landing."""
    rows = read_recheck(team, ports=ports)
    _mark_done(rows[index], when)
    _write_rows(team, rows, ports=ports)


def _write_rows(team, rows, *, ports: LandingPorts):
    """Publish the locked journal in one rename, retaining the runner's temporary name."""
    path = team.dir / "recheck.jsonl"
    tmp = path.with_name(f".{path.name}.tmp")
    ports.files.write_text(tmp, "".join(json.dumps(row) + "\n" for row in rows))
    ports.files.move_atomic(tmp, path)


def mark_recheck_done(team, index: int, when: str, *, ports: LandingPorts) -> None:
    with Lock(ports, team):
        _mark_recheck_done_unlocked(team, index, when, ports=ports)


def recheck_checkout_notice(team, row: dict, result: dict, *, ports: LandingPorts) -> bool:
    with ExitStack() as held:
        try:
            held.enter_context(Lock(ports, team))
        except LockRefused:
            return False
        rows = read_recheck(team, ports=ports)
        if row not in rows:
            return False
        current = rows[rows.index(row)]
        if "checkout_failed" in current:
            return False
        current["checkout_failed"] = result["time"]
        _write_rows(team, rows, ports=ports)
    team.notify(team.c("orchestrator", "orc"), "NOTE",
                f"Recheck checkout failed at M {row['M'][:10]} for work orders "
                f"{', '.join(result['set'])}: {' '.join(result['error'].splitlines())}; "
                "the recheck stays pending and is tried again each poll until the checkout works (git's error above "
                "names the cause)" + ("." if team.v55 else "; Stage 6 waits for it."))
    return True


def complete_recheck(team, rows: list[dict], stored: dict, when: str, *, ports: LandingPorts, result_ids=None) -> None:
    try:
        with Lock(ports, team):
            journal = read_recheck(team, ports=ports)
            reviews = []
            for row in rows:
                _mark_done(journal[journal.index(row)], when, result_ids)
                if not row.get("move"):
                    reviews.append([{key: value for key, value in landed_rec(team, wo, ports=ports).items() if key != "fixes"}
                                    for wo in row.get("set") or [row["wo"]]])
            ports.files.append(team.dir / "integration-results.jsonl", json.dumps(stored) + "\n")
            _write_rows(team, journal, ports=ports)
            for records in reviews:
                after_landing(team, records, ports=ports)
    except (LockRefused, Exception) as ex:
        team.log({"time": now(ports), "wos": [row["wo"] for row in rows],
                  "recheck_bookkeeping_error": f"{type(ex).__name__}: {ex}"})

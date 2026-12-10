from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


@host.contextmanager
def carry_review_fails(team: Team, rec: dict, rows: list[dict]) -> Iterator[None]:
    """Carry `rows` (review_fails of request rec's folder) out of the folder while it is removed in the `with` body:
    each is appended as one JSON line {zone, wo, unit, review, findings, time} to <team.dir>/reviews/<zone>.jsonl
    under FindingsLock before the body runs, so the G2 failures outlive the folder (the time is the row's, now() when
    it has none). An OSError on a row's write is one stderr line, and that row is not carried. If the body raises
    (SystemExit from die included), exactly the lines appended here are taken back out under the lock, so a retry
    carries them once, and the exception propagates; a back-out that fails is one stderr line. Nothing is written,
    and no folder made, when `rows` is empty."""
    carried = team.dir / "reviews" / f"{rec['zone']}.jsonl"
    added = []
    for row in rows:
        line = host.json.dumps({"zone": rec["zone"], "wo": rec["wo"], "unit": row.get("unit"),
                                "review": row.get("review"), "findings": row.get("findings"),
                                "time": row.get("time") or host.now()})
        try:
            carried.parent.mkdir(parents=True, exist_ok=True)
            with host.FindingsLock(team), carried.open("a") as log:
                log.write(line + "\n")
        except OSError as e:
            print(f"review {row.get('review')} unit {row.get('unit')} ({rec['wo']}) not carried: {e}",
                  file=host.sys.stderr)
            continue
        added.append(line)
    try:
        yield
    except BaseException:
        if added:
            _back_out(team, carried, added)
        raise


def _back_out(team: Team, carried: Path, added: list[str]) -> None:
    """Remove one copy of each of `added` from the carried file under FindingsLock; a failure is one stderr line."""
    try:
        with host.FindingsLock(team):
            lines = carried.read_text().splitlines()
            for line in added:
                if line in lines:
                    lines.remove(line)
            carried.write_text("".join(f"{line}\n" for line in lines))
    except Exception as e:      # the removal's own exception is the one that propagates
        print(f"{carried}: review failures of the removal that failed not taken back: {e}", file=host.sys.stderr)

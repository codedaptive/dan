"""cmd_findings_count: the findings of land/findings, of the sent-back records and of the G2 records
(reviews/<zone>.jsonl), counted; it writes nothing."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_findings_count(team: Team, a: object) -> None:
    """Count every finding row, every sent-back round and every finding of a G2 FAIL row (_g2_rows), whatever their state and
    whatever team.v55 is, with --zone and --until filters; print four lines of counts, the first
    `findings N: land/findings a, sent-back b, G2 c` (five on a team that runs ccjin, whose counts add "receipt" and a
    `by receipt:` line), or the counts as JSON with --json.

    --until keeps only what was filed at or before the time; a row or round whose time is missing or does not parse
    is left out, since it cannot be shown to be before it. A naive time, given or recorded, is local time."""
    until = None
    if a.until is not None:
        until = host.aware_time(a.until)
        if until is None:
            host.die(f"findings-count: --until {a.until!r} is not an ISO 8601 time")
    counts = host.finding_counts(_kept(list(host.all_findings(team)), a.zone, until),
                                 _kept(host.sent_back_records(team), a.zone, until), host.runs_ccjin(team),
                                 g2=_kept(_g2_rows(team), a.zone, until))
    if a.json:
        print(host.json.dumps(counts, indent=1))
    elif not counts["total"]:
        print("no findings")
    else:
        print(f"findings {counts['total']}: land/findings {counts['findings']}, sent-back {counts['sent_back']}, "
              f"G2 {counts['g2']}")
        for label, key in (("kind", "kind"), ("Reason", "reason"), ("raiser", "by"), ("receipt", "receipt")):
            if key in counts:
                print(f"by {label}: " + ", ".join(f"{name} {n}" for name, n in counts[key].items()))


def _kept(items: list[dict], zone: str | None, until: dt.datetime | None) -> list[dict]:
    """The items of zone (all with no zone) whose own time is at or before until (all with no until)."""
    return [x for x in items if (not zone or x.get("zone") == zone)
            and (until is None or ((t := host.aware_time(x.get("time"))) is not None and t <= until))]


def _g2_rows(team: Team) -> list[dict]:
    """Every line of team.dir/reviews/*.jsonl (files in name order) that parses as a JSON object whose findings is a
    list of objects; [] with no folder."""
    rows = []
    for path in sorted((team.dir / "reviews").glob("*.jsonl")):
        for line in path.read_text().splitlines():
            try:
                row = host.json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and isinstance(row.get("findings"), list) \
                    and all(isinstance(f, dict) for f in row["findings"]):
                rows.append(row)
    return rows

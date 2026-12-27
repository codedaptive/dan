"""finding_counts: the findings, sent-back findings and G2 review findings counted by kind, by Reason:, by who
raised them and by receipt."""

from __future__ import annotations

import datetime as dt
import json
import re

from dan.manifest.reader import runs_ccjin
from dan.landing.findings.raiser_name import raiser_name
from dan.landing.review.findings import all_findings
from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

NONE = "(none)"
NOT_GIVEN = "(not given)"


def finding_counts(
    findings: list[dict], sent_back: list[dict], receipts: bool = False, *, g2: list[dict] | tuple = ()
) -> dict:
    """{"total", "findings", "sent_back", "g2", "kind", "reason", "by"}, and "receipt" when receipts is true (a team
    that runs ccjin), over the land/findings rows, the findings inside the sent-back rounds and the findings inside
    the G2 FAIL rows of g2 (reviews/<zone>.jsonl); each count dict is ordered by count, highest first, then by name.

    A row counts under its kind and its by (not its also). A sent-back finding counts under its own kind when it is a
    str, else "(none)", and its raiser is Kong: send-back is his command (SPEC v5.5 §7.3). A G2 finding counts only
    in "total", "g2" and "reason", under its reason field (a bare tag; "(none)" when empty or not a str). By receipt
    (SPEC-tatertot-stage5 §5.3) a row is "id" when it names a receipt, "none" when its receipt is the word none, and
    "(not given)" when it has none; only land/findings rows are tallied by receipt, since a sent-back round's or a G2
    row's findings carry no receipt field."""
    sent = [f for record in sent_back for f in record["findings"]]
    reviewed = [f for row in g2 for f in row["findings"]]
    counts = {
        "total": len(findings) + len(sent) + len(reviewed),
        "findings": len(findings),
        "sent_back": len(sent),
        "g2": len(reviewed),
        "kind": _tally([_text(f.get("kind")) for f in [*findings, *sent]]),
        "reason": _tally(
            [_reason(f.get("what")) for f in [*findings, *sent]] + [_text(f.get("reason")) or NONE for f in reviewed]
        ),
        "by": _tally([_text(f.get("by")) for f in findings] + ["Kong"] * len(sent)),
    }
    if receipts:
        counts["receipt"] = _tally([_receipt(f.get("receipt")) for f in findings])
    return counts


def _text(value: object) -> str:
    """value when it is a str, else "(none)"."""
    return value if isinstance(value, str) else NONE


def _reason(what: object) -> str:
    """The first Reason: tag in what, its case kept; "(none)" when what has none or is not a str."""
    match = re.search(r"Reason:\s*([A-Za-z][A-Za-z0-9_-]*)", what) if isinstance(what, str) else None
    return match.group(1) if match else NONE


def _receipt(value: object) -> str:
    """The receipt kind of a finding's receipt field: "(not given)", "none" or "id"."""
    if not isinstance(value, str):
        return NOT_GIVEN
    return "none" if value == "none" else "id"


def _tally(names: list[str]) -> dict:
    """Each name's count, by count descending, then name ascending."""
    counts: dict[str, int] = {}
    for name in names:
        counts[name] = counts.get(name, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def aware_time(value: object) -> dt.datetime | None:
    """value as an aware datetime, a naive one taken as local time; None when it is not an ISO 8601 str."""
    try:
        return dt.datetime.fromisoformat(value).astimezone()
    except (TypeError, ValueError):
        return None


def cmd_findings_count(ports: LandingPorts, team: Team, a: object) -> None:
    """Count every finding row, every sent-back round and every finding of a G2 FAIL row (_g2_rows), whatever their state,
    with --zone and --until filters; print four lines of counts, the first
    `findings N: land/findings a, sent-back b, G2 c` (five on a team that runs ccjin, whose counts add "receipt" and a
    `by receipt:` line), or the counts as JSON with --json.

    --until keeps only what was filed at or before the time; a row or round whose time is missing or does not parse
    is left out, since it cannot be shown to be before it. A naive time, given or recorded, is local time."""
    until = None
    if a.until is not None:
        until = aware_time(a.until)
        if until is None:
            die(ports, f"findings-count: --until {a.until!r} is not an ISO 8601 time")
    counts = finding_counts(
        _kept(list(all_findings(team, ports=ports)), a.zone, until),
        _kept(ports.sent_back_records(team), a.zone, until),
        runs_ccjin(team),
        g2=_kept(_g2_rows(ports, team), a.zone, until),
    )
    if a.json:
        ports.output(json.dumps(counts, indent=1))
    elif not counts["total"]:
        ports.output("no findings")
    else:
        ports.output(
            f"findings {counts['total']}: land/findings {counts['findings']}, sent-back {counts['sent_back']}, "
            f"change review {counts['g2']}"
        )
        for label, key in (("kind", "kind"), ("Reason", "reason"), ("raiser", "by"), ("receipt", "receipt")):
            if key in counts:
                ports.output(
                    f"by {label}: "
                    + ", ".join(f"{raiser_name(name) if key == 'by' else name} {n}" for name, n in counts[key].items())
                )


def _kept(items: list[dict], zone: str | None, until: dt.datetime | None) -> list[dict]:
    """The items of zone (all with no zone) whose own time is at or before until (all with no until)."""
    return [
        x
        for x in items
        if (not zone or x.get("zone") == zone)
        and (until is None or ((t := aware_time(x.get("time"))) is not None and t <= until))
    ]


def _g2_rows(ports: LandingPorts, team: Team) -> list[dict]:
    """Every line of team.dir/reviews/*.jsonl (files in name order) that parses as a JSON object whose findings is a
    list of objects; [] with no folder."""
    rows = []
    for path in sorted(ports.files.glob((team.dir / "reviews"), "*.jsonl")):
        for line in ports.files.read_text(path).splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if (
                isinstance(row, dict)
                and isinstance(row.get("findings"), list)
                and all(isinstance(f, dict) for f in row["findings"])
            ):
                rows.append(row)
    return rows

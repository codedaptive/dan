"""finding_counts: the findings, sent-back findings and G2 review findings counted by kind, by Reason:, by who
raised them and by receipt."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

NONE = "(none)"
NOT_GIVEN = "(not given)"


def finding_counts(findings: list[dict], sent_back: list[dict], receipts: bool = False, *,
                   g2: list[dict] | tuple = ()) -> dict:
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
    counts = {"total": len(findings) + len(sent) + len(reviewed), "findings": len(findings), "sent_back": len(sent),
              "g2": len(reviewed),
              "kind": _tally([_text(f.get("kind")) for f in [*findings, *sent]]),
              "reason": _tally([_reason(f.get("what")) for f in [*findings, *sent]]
                               + [_text(f.get("reason")) or NONE for f in reviewed]),
              "by": _tally([_text(f.get("by")) for f in findings] + ["Kong"] * len(sent))}
    if receipts:
        counts["receipt"] = _tally([_receipt(f.get("receipt")) for f in findings])
    return counts


def _text(value: object) -> str:
    """value when it is a str, else "(none)"."""
    return value if isinstance(value, str) else NONE


def _reason(what: object) -> str:
    """The first Reason: tag in what, its case kept; "(none)" when what has none or is not a str."""
    match = host.re.search(r"Reason:\s*([A-Za-z][A-Za-z0-9_-]*)", what) if isinstance(what, str) else None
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

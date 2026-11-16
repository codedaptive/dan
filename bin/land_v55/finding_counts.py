"""finding_counts: the findings and sent-back findings counted by kind, by Reason: and by who raised them."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

NONE = "(none)"


def finding_counts(findings: list[dict], sent_back: list[dict]) -> dict:
    """{"total", "findings", "sent_back", "kind", "reason", "by"} over the land/findings rows and the findings inside
    the sent-back records; each count dict is ordered by count, highest first, then by name.

    A row counts under its kind and its by (not its also). A sent-back finding has no kind, and its raiser is Kong:
    send-back is his command (SPEC v5.5 §7.3)."""
    sent = [f for record in sent_back for f in record["findings"]]
    kinds = [_text(f.get("kind")) for f in findings] + [NONE] * len(sent)
    raisers = [_text(f.get("by")) for f in findings] + ["Kong"] * len(sent)
    reasons = [_reason(f.get("what")) for f in [*findings, *sent]]
    return {"total": len(findings) + len(sent), "findings": len(findings), "sent_back": len(sent),
            "kind": _tally(kinds), "reason": _tally(reasons), "by": _tally(raisers)}


def _text(value: object) -> str:
    """value when it is a str, else "(none)"."""
    return value if isinstance(value, str) else NONE


def _reason(what: object) -> str:
    """The first Reason: tag in what, its case kept; "(none)" when what has none or is not a str."""
    match = host.re.search(r"Reason:\s*([A-Za-z][A-Za-z-]*)", what) if isinstance(what, str) else None
    return match.group(1) if match else NONE


def _tally(names: list[str]) -> dict:
    """Each name's count, by count descending, then name ascending."""
    counts: dict[str, int] = {}
    for name in names:
        counts[name] = counts.get(name, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: (-item[1], item[0])))

"""Whether a change-reviewer's FAIL has only security findings (SPEC-tatertot-stage4 §4.2).

The reviewer marks a security finding with `Kind: security` beside its `Reason:` line. Such a FAIL
is recorded with security: true and does not count against the unit's three tries.
"""
import re

REASON = re.compile(r"\bReason:")
SECURITY_KIND = re.compile(r"\bKind:\s*security\b", re.IGNORECASE)


def security_only(text: str) -> bool:
    """True when the text has at least one `Reason:` finding and as many `Kind: security` marks."""
    reasons = len(REASON.findall(text))
    return reasons > 0 and len(SECURITY_KIND.findall(text)) >= reasons

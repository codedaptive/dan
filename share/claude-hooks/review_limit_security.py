"""Whether a change-reviewer's FAIL has only security findings (SPEC-tatertot-stage4 §4.2).

The reviewer marks a security finding with `Kind: security` beside its `Reason:` line. Such a FAIL
is recorded with security: true and does not count against the unit's three tries. Each finding's
kind is read as review_limit_findings.py parses it, so "Kind: security" quoted in a finding's
prose, or a kind such as "security-extra", does not make it a security finding.
"""
from review_limit_findings import review_findings


def security_only(text: str) -> bool:
    """True when the text has at least one finding and every finding's kind is "security"."""
    findings = review_findings(text, "")
    return bool(findings) and all(f["kind"] == "security" for f in findings)

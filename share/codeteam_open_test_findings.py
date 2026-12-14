"""Which findings a Stage 5 recheck may add to or close (rule 13, Bob 2026-11-17; D553, creator #4628).

A recheck's passing test closes its open test finding and a failing one adds the recheck's M to it. Validation's
findings are Stage 6's to close, never a recheck's. With rule 13 one recheck covers a whole batch, so this choice
sits on its own, out of apply_recheck_findings, to keep that function small.
"""
from dan.model.records import Finding

from collections.abc import Iterable


def open_test_findings(findings: Iterable[Finding]) -> list[Finding]:
    """The open findings that name a test, except those filed by validation, in their given order."""
    return [fix for fix in findings if fix["state"] == "open" and "test" in fix and fix.get("by") != "validation"]

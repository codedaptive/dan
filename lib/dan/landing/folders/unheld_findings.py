def unheld_findings(rec: dict, findings: list[dict]) -> list[dict]:
    """Those of `findings` (security_findings of request rec's folder) that no join held, in order: the ones whose
    [where, text] is not in the record's "findings_held"; all of them when the record has none."""
    held = rec.get("findings_held", [])
    return [finding for finding in findings if [finding.get("where"), finding.get("text")] not in held]

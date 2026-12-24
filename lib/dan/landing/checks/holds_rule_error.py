def holds_rule_error(report: dict) -> bool:
    """Whether report's findings list holds a severity-"error" finding whose kind is not "security"."""
    findings = report.get("findings")
    return isinstance(findings, list) and any(
        isinstance(f, dict) and f.get("severity") == "error" and f.get("kind") != "security" for f in findings
    )

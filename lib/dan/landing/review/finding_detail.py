"""finding_detail: the words that describe one filed finding in an advisory NOTE."""


def finding_detail(a, about: str, me: str) -> str:
    """The zone, what finding `a` is on (`about`), severity, kind, place, text, owner when named and filer `me`."""
    belongs = f" | belongs: {a.belongs}" if a.belongs else ""
    return f"zone {a.zone} | {about} | sev {a.severity} {a.kind} | {a.where}: {a.what}{belongs} | from {me}."

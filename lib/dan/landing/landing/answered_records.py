from dan.landing.landing.outcomes import SUMMARY_LINE


def answered_records(text: str) -> list[str]:
    """The record paths on text's zone-test summary lines that end `; answered from record <path>`, in order, each
    once."""
    return list(dict.fromkeys(m["path"] for m in SUMMARY_LINE.finditer(text) if m["answered"]))

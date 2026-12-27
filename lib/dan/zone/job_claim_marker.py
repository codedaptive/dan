from pathlib import Path


def job_claim_marker(q, ticket) -> Path:
    return Path(q) / f"{ticket}.claim"

"""What launching a Claude child answers."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ClaudeChildLaunch:
    """A started child has an id and a report file; one that did not start has a reason."""

    started: bool
    child_id: str | None
    report_file: Path | None
    reason: str | None

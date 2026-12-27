from __future__ import annotations

import errno
from pathlib import Path
from typing import TYPE_CHECKING

from dan.model.errors import TextError
from dan.model.job_claim import JobClaim

if TYPE_CHECKING:
    from dan.ports.files import Files


class JobClaimMarker:
    ABSENT = "absent"

    def __init__(self, files: Files, q: Path):
        self.files = files
        self.q = q

    def path(self, ticket: str) -> Path:
        return self.q / f"{ticket}.claim"

    def claim(self, ticket: str, claim: JobClaim) -> bool:
        return self.files.create_exclusive(self.path(ticket), claim.format())

    def read(self, ticket: str) -> JobClaim | None | str:
        try:
            return JobClaim.parse(self.files.read_text(self.path(ticket)))
        except OSError as error:
            return self.ABSENT if error.errno == errno.ENOENT else None
        except TextError:
            return None

    def remove(self, ticket: str) -> None:
        self.files.remove(self.path(ticket), missing_ok=True)

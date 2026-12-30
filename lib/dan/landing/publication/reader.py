from dataclasses import dataclass
from pathlib import Path

from dan.landing.records.request_record import request_record
from dan.ports.files import Files


@dataclass(frozen=True)
class _PublicationReader:
    files: Files
    wo_dir: Path

    def observe(self, zone: str, request: str) -> tuple[str, str | None, str | None] | None:
        found = request_record(self.files, self.wo_dir, zone, request)
        if found is None:
            return None
        match found[1]:
            case {"published": {"state": "published", "step": None, "reason": None}}:
                return "published", None, None
            case {"failure": {"state": "failed", "step": str() as step, "reason": str() as reason}}:
                return "failed", step, reason
            case {"push_pending": {"state": "push-pending", "step": None, "reason": None}}:
                return "push-pending", None, None
        return None


def publication_reader(files: Files, team_root: Path | str) -> _PublicationReader:
    return _PublicationReader(files, Path(team_root) / "land" / "wo")

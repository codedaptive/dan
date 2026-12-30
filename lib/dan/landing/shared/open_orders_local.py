from __future__ import annotations

import errno
import json
from pathlib import Path

from dan.landing.land_files import RETIRED_SETS_DIR, SETS_FILE
from dan.landing.records.request_record import request_record
from dan.landing.shared.records import open_records, read_record
from dan.zone.storage import is_file

_CLOSED = (".retired.json", ".landed.json")


def _path(team, wo: str, state: str = "") -> Path:
    return team.dir / "wo" / f"{wo}{state}.json"


class LocalOpenOrders:
    """OpenOrders over the record files in the team's land/ folder, read through ports.files."""

    def __init__(self, ports):
        self.ports = ports

    def open_records(self, team):
        return open_records(self.ports, team)

    def readable_open_records(self, team):
        """Open records by file name, read as taken; one that cannot be read or parsed is skipped."""
        for path in sorted(self.record_files(team)):
            if path.name.endswith(_CLOSED):
                continue
            try:
                record = json.loads(self.ports.files.read_text(path))
            except (OSError, ValueError):
                continue
            yield record

    def record_files(self, team):
        """Every record file, live, landed or retired, in no set order."""
        return self.ports.files.glob(team.dir / "wo", "*.json")

    def record_at(self, path):
        """A listed order can disappear during retirement or be halfway through a write."""
        try:
            return json.loads(self.ports.files.read_text(path))
        except OSError as error:
            if error.errno != errno.ENOENT:
                raise
        except ValueError:
            pass
        return None

    def records_live_first(self, team):
        for path in sorted(self.record_files(team), key=lambda path: path.name.endswith(_CLOSED)):
            try:
                record = read_record(self.ports.files, path, {})
            except ValueError:
                continue
            yield record

    def retired_records(self, team):
        for path in self.ports.files.glob(team.dir / "wo", "*.retired.json"):
            try:
                record = read_record(self.ports.files, path, {})
            except ValueError:
                continue
            yield record

    def is_open(self, team, wo):
        return self.ports.files.exists(_path(team, wo))

    def is_landed(self, team, wo):
        return self.ports.files.exists(_path(team, wo, ".landed"))

    def is_retired(self, team, wo):
        return self.ports.files.exists(_path(team, wo, ".retired"))

    def read_open(self, team, wo):
        """The live record; raises when it is absent or cannot be read or parsed."""
        return json.loads(self.ports.files.read_text(_path(team, wo)))

    def read_retired(self, team, wo):
        """The retired record; raises when it is absent or cannot be read or parsed."""
        return json.loads(self.ports.files.read_text(_path(team, wo, ".retired")))

    def landed_record(self, team, wo):
        return self._if_present(_path(team, wo, ".landed"))

    def _if_present(self, path):
        return json.loads(self.ports.files.read_text(path)) if self.ports.files.exists(path) else None

    def request_record(self, wo_dir, zone, wo):
        return request_record(self.ports.files, wo_dir, zone, wo)

    def open_stamp(self, team, besides):
        """The first docs stamp by name, other than besides, that is neither landed nor retired."""
        for path in sorted(self.ports.files.glob(team.dir / "wo", "docs-stamp-*.json")):
            name = path.name[: -len(".json")]
            if (name != besides and "." not in name
                    and not self.is_landed(team, name) and not self.is_retired(team, name)):
                return name
        return None

    def landed_stamp_records(self, team):
        for path in self.ports.files.glob(team.dir / "wo", "docs-stamp-*.landed.json"):
            try:
                record = json.loads(self.ports.files.read_text(path))
            except (OSError, ValueError):
                continue
            yield path.name[: -len(".landed.json")], record

    def is_relanded(self, team, zone, orig):
        """Whether an open or landed v2-reland record is for orig, by its name or its reland_of."""
        return any(
            path.name.startswith(f"v2-reland-{zone}-{orig[:8]}.")
            or json.loads(self.ports.files.read_text(path)).get("reland_of") == orig
            for path in self.ports.files.glob(team.dir / "wo", "v2-reland-*.json")
            if not path.name.endswith(".retired.json")
        )

    def sets(self, team):
        """The live landing sets; {} when the sets file is absent."""
        return read_record(self.ports.files, team.dir / SETS_FILE, {})

    def present_sets(self, team):
        """The live landing sets, {} when the sets file does not show as existing."""
        path = team.dir / SETS_FILE
        return json.loads(self.ports.files.read_text(path)) if self.ports.files.exists(path) else {}

    def set_names(self, team):
        """The live landing sets' names; none unless the sets path is a regular file."""
        path = team.dir / SETS_FILE
        return list(json.loads(self.ports.files.read_text(path))) if is_file(path, ports=self.ports) else []

    def retired_set(self, team, name):
        return read_record(self.ports.files, team.dir / RETIRED_SETS_DIR / f"{name}.retired.json", None)

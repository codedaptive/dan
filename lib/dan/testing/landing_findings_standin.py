import json
from argparse import Namespace
from collections.abc import Callable
from pathlib import Path

from dan.paths.lane import safe
from dan.ports.team import LandingTeam as Team


class LandingFindingsStandin:
    def __init__(
        self, *, filter_rows: Callable[[list[dict], Namespace], list[dict]], count_rows: Callable[..., dict],
        damaged: set[tuple[Path, str]] | None = None
    ) -> None:
        self._filter_rows = filter_rows
        self._count_rows = count_rows
        self._records: dict[tuple[Path, str], str] = {}
        self._damaged = set() if damaged is None else damaged

    def file(self, team: Team, key: str, build: Callable[[list[dict]], list[dict]]) -> list[dict]:
        record = team.dir, safe(key)
        items = self._load(record)
        rows = build(list(items))
        if rows:
            self._records[record] = json.dumps(items + rows)
        return rows

    def get(
        self, team: Team, key: str | None = None, *, open_only: bool = False, zone: str | None = None
    ) -> list[dict]:
        items = self._all(team.dir) if key is None else self._load((team.dir, safe(key)))
        return self._filter_rows(items, Namespace(open=open_only, zone=zone))

    def tally(
        self, findings: list[dict], sent_back: list[dict], receipts: bool = False, *,
        g2: list[dict] | tuple[dict, ...] = ()
    ) -> dict:
        return self._count_rows(findings, sent_back, receipts, g2=g2)

    def _load(self, record: tuple[Path, str]) -> list[dict]:
        if record in self._damaged:
            raise json.JSONDecodeError("damaged findings record", "", 0)
        return json.loads(self._records.get(record, "[]"))

    def _all(self, folder: Path) -> list[dict]:
        records = sorted(
            (record for record in self._records.keys() - self._damaged if record[0] == folder),
            key=lambda record: f"{record[1]}.json",
        )
        return [row for record in records for row in self._load(record)]

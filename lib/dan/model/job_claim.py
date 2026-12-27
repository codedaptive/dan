from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class JobClaim:
    pid: int
    host: str
    time: float

    def format(self) -> str:
        return json.dumps(asdict(self), sort_keys=True) + "\n"

    @classmethod
    def parse(cls, text: str) -> JobClaim | None:
        try:
            record = json.loads(text)
        except ValueError:
            return None
        if not isinstance(record, dict):
            return None
        pid, host, time = record.get("pid"), record.get("host"), record.get("time")
        if type(pid) is not int or type(host) is not str or type(time) not in (int, float):
            return None
        return cls(pid, host, float(time))

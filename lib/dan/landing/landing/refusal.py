import json
import re

from dan.ports.landing import LandingPorts


_SUMMARY = re.compile(r"zone-test: REFUSED \(exit [^)]+\); (?:answered from )?record (\S+)")


def _record_reason(ports: LandingPorts, path: str) -> str | None:
    try:
        record = json.loads(ports.files.read_text(path))
    except (OSError, ValueError):
        return None
    match record:
        case {"result": "REFUSED", "reason": str(reason)}:
            return reason
    return None


def refusal(ports: LandingPorts, rc: int, lines: list[str]) -> str | None:
    summary = reason = None
    for line in lines:
        if summary is None and (match := _SUMMARY.search(line)):
            if (record_reason := _record_reason(ports, match[1])) is not None:
                return record_reason
            summary = line.strip()
        if reason is None and line.lstrip().startswith(("REFUSED:", "zone-test: REFUSED:")):
            reason = line.strip().removeprefix("zone-test: ")
    return (reason or summary) if summary or rc else None

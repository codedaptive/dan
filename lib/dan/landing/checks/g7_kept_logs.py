import json
from pathlib import Path

from dan.ports.landing import LandingPorts
from dan.zone.storage import is_file


def g7_kept_logs(ports: LandingPorts, sources: list[str], copies: list[str]) -> None:
    if len(sources) != len(copies):
        return
    for source, copy in zip(map(Path, sources), map(Path, copies), strict=True):
        try:
            record = json.loads(ports.files.read_text(copy))
            log = source.parent / record["log"]
            if not is_file(log, ports=ports):
                continue
            name = copy.name.removesuffix(source.name) + log.name
            ports.files.copy_metadata_and_bytes(log, copy.with_name(name))
            ports.files.write_text(copy, json.dumps(record | {"log": name}, indent=1) + "\n")
        except (OSError, ValueError, KeyError, TypeError):
            continue

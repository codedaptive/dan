from pathlib import Path

from dan.paths.wuji_record import wuji_record


def wuji_request_dir(folder: Path, *, ports) -> Path | None:
    found = wuji_record(ports.files, folder)
    return ports.files.resolve(found.git_dir) if found and found.kind == "request" else None

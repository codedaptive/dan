from pathlib import Path

from dan.zone.wuji_request_dir import wuji_request_dir


def whole_set_in_request(root: Path, *, ports) -> bool:
    return wuji_request_dir(root, ports=ports) is not None

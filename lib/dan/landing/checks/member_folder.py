from pathlib import Path

from dan.ports.landing import LandingPorts


def member_folder(ports: LandingPorts, zone: str, record: dict | None) -> Path | None:
    if not isinstance(record, dict) or record.get("zone") != zone or not record.get("tree"):
        return None
    tree = Path(record["tree"])
    return tree if ports.files.is_dir(tree) else None

from __future__ import annotations

host: object


def open_request(record: dict, zone: str) -> bool:
    """An unjoined request of this zone with its folder still present."""
    return (record.get("zone") == zone and "joined" not in record
            and bool(record.get("tree")) and host.Path(record["tree"]).is_dir())

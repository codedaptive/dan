from __future__ import annotations


def lane_jin_toml(path: str | None, ccjin: bool) -> list[str]:
    """The lane's own jin.toml, which a folder zone of a ccjin team keeps in its zone path
    (SPEC-tatertot-stage5-2026-11-22.md:346-347): ["<path>/jin.toml"] when the team runs ccjin and the lane's path
    is a folder; [] otherwise, and for a lane at the root (None, "" or "."), whose jin.toml is the top one. Its caller,
    zone_folder_paths, keeps the path only when the commit it reads tracks the file."""
    folder = (path or "").strip("/")
    return [f"{folder}/jin.toml"] if ccjin and folder not in ("", ".") else []

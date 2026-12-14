from pathlib import Path

from dan.team.entries import entries


def retired_work_orders(files, land_dir: Path | str) -> frozenset[str]:
    """Names with a land_dir/wo/<wo>.retired.json marker and no live <wo>.json record."""
    folder = Path(land_dir, "wo")
    retired = set()
    for marker in entries(files, folder, "*.retired.json"):
        name = marker.name.removesuffix(".retired.json")
        if not files.exists(folder / f"{name}.json"):
            retired.add(name)
    return frozenset(retired)

from pathlib import Path


def retired_work_orders(land_dir: Path | str) -> frozenset[str]:
    """Names with a land_dir/wo/<wo>.retired.json marker and no live <wo>.json record."""
    folder = Path(land_dir, "wo")
    retired = set()
    for marker in folder.glob("*.retired.json"):
        name = marker.name.removesuffix(".retired.json")
        if not (folder / f"{name}.json").exists():
            retired.add(name)
    return frozenset(retired)

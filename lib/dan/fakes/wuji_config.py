from dan.model.wuji import PUBLISH_EVIDENCE


def wuji_config(
    base: str, integration: str, zones: dict[str, list[str]], remote: str,
    root_files: tuple[str, ...], build_dirs: tuple[str, ...], held: dict,
) -> dict:
    return {
        "cap_bytes": 5_242_880,
        "floor_bytes": 10_000_000_000,
        "formatter": None,
        **held,
        "origin_branch": base,
        "integration_branch": integration,
        "remote": remote,
        "zones": {zone: {"paths": list(paths)} for zone, paths in zones.items()},
        "root_files": list(root_files),
        "build_dirs": list(build_dirs) or ["target"],
        "evidence": {
            "land": ["approval"],
            "publish": ["|".join(PUBLISH_EVIDENCE)],
            "hotfix": ["hotfix-tested"],
        },
    }

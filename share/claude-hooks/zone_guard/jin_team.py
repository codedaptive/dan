import tomllib

from zone_guard.manifest import manifest


def jin_team() -> bool:
    """True when this team's manifest lists "jin.toml" in its [land] root_files: the team keeps its receipts with
    ccjin, so only ccjin writes under validation/jin/ (SPEC-tatertot-stage5 section 5, Guard). A manifest that cannot
    be opened, decoded or parsed gives False, and the team's writes are judged as for any other team."""
    try:
        with open(manifest(), "rb") as f:
            data = tomllib.load(f)
    except (OSError, ValueError):   # TOMLDecodeError and a non-UTF-8 file's UnicodeDecodeError are both ValueError
        return False
    return "jin.toml" in ((data.get("land") or {}).get("root_files") or [])

from pathlib import Path

from dan.landing.shared.zone_mk import zone_mk
from dan.ports.landing import LandingPorts
from dan.zone.storage import children, is_file


def clean_dirs(ports: LandingPorts) -> tuple[str, ...]:
    """The folders `make zone-clean` removes: the words of zone/zone.mk's `CLEAN_DIRS ?=` line, read at each call so
    zone.mk stays their one source."""
    for line in ports.files.read_text(zone_mk(ports)).splitlines():
        name, sep, words = line.partition("?=")
        if sep and name.strip() == "CLEAN_DIRS":
            return tuple(words.split())
    return ()


# The caches a test run or the code index leaves in a request folder: pytest's, Python's and CodeGraph's.
_GENERATED_CACHE_DIRS = (".pytest_cache", "__pycache__", ".codegraph")


def generated_cache(ports: LandingPorts, entry: Path) -> bool:
    """Whether a top-level request-folder entry is generated and safe to delete with the folder: a non-symlink
    `.pytest_cache`, `__pycache__` or `.codegraph` directory, a non-symlink directory clean_dirs names (the build
    output `make zone-clean` removes), or a regular `.test-record*` file (the zone tool's test records)."""
    if ports.files.is_link(entry):
        return False
    if entry.name.startswith(".test-record"):
        return is_file(entry, ports=ports)
    return entry.name in (*_GENERATED_CACHE_DIRS, *clean_dirs(ports)) and ports.files.is_dir(entry)


def cache_shell(ports: LandingPorts, tree: Path) -> bool:
    """Whether tree is a real (non-symlink) directory whose every entry is generated (generated_cache); an empty
    directory is one."""
    if ports.files.is_link(tree) or not ports.files.is_dir(tree):
        return False
    return all(generated_cache(ports, entry) for entry in children(tree, ports=ports))

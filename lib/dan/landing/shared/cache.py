from pathlib import Path

from dan.paths.build_output_dirs import BUILD_OUTPUT_DIRS
from dan.ports.landing import LandingPorts
from dan.zone.storage import children, is_file


# The caches a test run or the code index leaves in a request folder: pytest's, Python's and CodeGraph's.
_GENERATED_CACHE_DIRS = (".pytest_cache", "__pycache__", ".codegraph")


def generated_cache(ports: LandingPorts, entry: Path) -> bool:
    if ports.files.is_link(entry):
        return False
    if entry.name.startswith(".test-record"):
        return is_file(entry, ports=ports)
    return entry.name in (*_GENERATED_CACHE_DIRS, *BUILD_OUTPUT_DIRS) and ports.files.is_dir(entry)


def cache_shell(ports: LandingPorts, tree: Path) -> bool:
    """Whether tree is a real (non-symlink) directory whose every entry is generated (generated_cache); an empty
    directory is one."""
    if ports.files.is_link(tree) or not ports.files.is_dir(tree):
        return False
    return all(generated_cache(ports, entry) for entry in children(tree, ports=ports))

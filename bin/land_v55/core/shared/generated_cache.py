# generated_cache: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# The caches a test run or the code index leaves in a request folder: pytest's, Python's and CodeGraph's.
_GENERATED_CACHE_DIRS = (".pytest_cache", "__pycache__", ".codegraph")


def generated_cache(entry: Path) -> bool:
    """Whether a top-level request-folder entry is generated and safe to delete with the folder: a non-symlink
    `.pytest_cache`, `__pycache__` or `.codegraph` directory, a non-symlink directory clean_dirs names (the build
    output `make zone-clean` removes), or a regular `.test-record*` file (the zone tool's test records)."""
    if entry.is_symlink():
        return False
    if entry.name.startswith(".test-record"):
        return entry.is_file()
    return entry.name in (*_GENERATED_CACHE_DIRS, *clean_dirs()) and entry.is_dir()

# docs_only: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def docs_only(files: list[str], suffixes: Iterable[str]) -> bool:
    return bool(files) and all(f.endswith(tuple(suffixes)) for f in files)

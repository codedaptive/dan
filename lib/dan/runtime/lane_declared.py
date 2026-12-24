from fnmatch import fnmatch
from os.path import normpath
from pathlib import Path


def glob_parts(glob: str) -> tuple[str, str]:
    parent, _, pattern = glob.strip("/").rpartition("/")
    return parent, pattern


def glob_owns(glob: str, name: str, path: str) -> bool:
    parent, pattern = glob_parts(glob)
    return fnmatch(name, pattern) and normpath(path or ".") == (f"{parent}/{name}" if parent else name)


def lane_declared(lane_specs: list, name: str, rec: dict) -> bool:
    for spec in lane_specs:
        if spec.get("repo"):
            if spec.get("name") == name:
                return True
        elif "glob" in spec:
            if glob_owns(spec["glob"], name, rec.get("path", "")):
                return True
        elif "path" in spec:
            if (spec.get("name") or Path(spec["path"].strip("/") or ".").name) == name:
                return True
    return False

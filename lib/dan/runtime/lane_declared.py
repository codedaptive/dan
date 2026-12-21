from fnmatch import fnmatch
from os.path import normpath
from pathlib import Path


def lane_declared(lane_specs: list, name: str, rec: dict) -> bool:
    for spec in lane_specs:
        if spec.get("repo"):
            if spec.get("name") == name:
                return True
        elif "glob" in spec:
            g = spec["glob"].strip("/")
            parent, pattern = g.rsplit("/", 1) if "/" in g else ("", g)
            if fnmatch(name, pattern) and normpath(rec.get("path") or ".") == (f"{parent}/{name}" if parent else name):
                return True
        elif "path" in spec:
            if (spec.get("name") or Path(spec["path"].strip("/") or ".").name) == name:
                return True
    return False

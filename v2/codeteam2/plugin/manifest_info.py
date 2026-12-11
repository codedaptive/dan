import tomllib
from pathlib import Path


def manifest_info(manifest):
    m = tomllib.loads(Path(manifest).read_text())
    return m.get("product", ""), m.get("v2", {}).get("herdr_session", "codeteam")

import json
from pathlib import Path

from dan.manifest.reader import loads
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts


def package_version(ports: LandingPorts, repo: Path, commit: str) -> str | None:
    for name in ("Cargo.toml", "package.json", "pyproject.toml"):
        try:
            data = ports.git_history.blob(str(repo), f"{commit}:{name}")
        except GitError:
            continue
        if name == "Cargo.toml":
            cargo = loads(data)
            version = cargo.get("workspace", {}).get("package", {}).get("version")
            if version is None:
                version = cargo.get("package", {}).get("version")
        elif name == "package.json":
            version = json.loads(data).get("version")
        else:
            version = loads(data).get("project", {}).get("version")
        if isinstance(version, str):
            return version
    return None

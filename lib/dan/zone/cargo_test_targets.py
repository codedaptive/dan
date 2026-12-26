import posixpath
import tomllib
from pathlib import Path


def cargo_test_targets(crate: Path, *, ports) -> dict[str, str]:
    """{path relative to the crate: name} of each [[test]] entry in its Cargo.toml that gives both."""
    try:
        manifest = tomllib.loads(ports.files.read_text(crate / "Cargo.toml"))
    except (OSError, ValueError):
        return {}
    return {posixpath.normpath(test["path"]): test["name"] for test in manifest.get("test", [])
            if "path" in test and "name" in test}

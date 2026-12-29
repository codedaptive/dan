"""The parsed Cargo.toml of a folder."""
import tomllib
from pathlib import Path

from dan.zone.storage import is_file


def cargo_manifest(folder: Path, *, ports) -> dict | None:
    manifest = folder / "Cargo.toml"
    if not is_file(manifest, ports=ports):
        return None
    try:
        return tomllib.loads(ports.files.read_text(manifest, errors="replace"))
    except tomllib.TOMLDecodeError:
        return None

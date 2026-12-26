import sys
from pathlib import Path

from dan.manifest.with_keys import with_keys
from dan.ports.files import Files


def write_manifest_keys(files: Files, manifest: Path, top: dict[str, str], branches: dict[str, str]) -> None:
    text = files.read_text(manifest)
    try:
        updated = with_keys(text, top, branches)
    except ValueError as error:
        sys.exit(f"{manifest}: {error}")
    files.write_atomic(manifest, updated, preserve_mode=True)

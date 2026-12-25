import sys
import tomllib
from pathlib import Path

from dan.manifest.with_keys import with_keys
from dan.ports.files import Files


def _is_blank_answer(line: str, branches: dict[str, str]) -> bool:
    try:
        values = tomllib.loads(line)
    except tomllib.TOMLDecodeError:
        return False
    return any(key in branches and isinstance(value, str) and not value.strip()
               for key, value in values.items())


def _without_blank_answers(text: str, branches: dict[str, str]) -> str:
    kept = []
    in_branches = False
    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith("["):
            in_branches = line.partition("#")[0].strip() == "[branches]"
        if not (in_branches and _is_blank_answer(line, branches)):
            kept.append(line)
    return "".join(kept)


def write_manifest_keys(files: Files, manifest: Path, top: dict[str, str], branches: dict[str, str]) -> None:
    text = files.read_text(manifest)
    try:
        updated = with_keys(_without_blank_answers(text, branches), top, branches)
    except ValueError as error:
        sys.exit(f"{manifest}: {error}")
    files.write_atomic(manifest, updated, preserve_mode=True)

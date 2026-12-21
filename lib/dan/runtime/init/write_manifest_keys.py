import json
import sys
import tomllib
from pathlib import Path

from dan.ports.files import Files


def _lines(values: dict[str, str]) -> list[str]:
    return [f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in values.items()]


def _insert(text: str, top: dict[str, str], branches: dict[str, str]) -> str:
    lines = text.splitlines(keepends=True)
    if lines and not text.endswith("\n"):
        lines[-1] += "\n"
    first = next((i for i, line in enumerate(lines) if line.lstrip().startswith("[")), len(lines))
    lines[first:first] = _lines(top)
    if branches:
        for i, line in enumerate(lines):
            if line.partition("#")[0].strip() == "[branches]":
                lines[i + 1:i + 1] = _lines(branches)
                break
        else:
            lines.extend(["\n[branches]\n", *_lines(branches)])
    return "".join(lines)


def write_manifest_keys(files: Files, manifest: Path, top: dict[str, str], branches: dict[str, str]) -> None:
    text = files.read_text(manifest)
    updated = _insert(text, top, branches)
    try:
        expected = tomllib.loads(text)
        expected.update(top)
        if branches:
            expected.setdefault("branches", {}).update(branches)
        if tomllib.loads(updated) != expected:
            sys.exit(f"{manifest}: adding team answers would change other manifest values")
    except tomllib.TOMLDecodeError as error:
        sys.exit(f"{manifest}: {error}")
    files.write_atomic(manifest, updated, preserve_mode=True)

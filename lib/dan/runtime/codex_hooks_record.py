import hashlib
from pathlib import Path

from dan.manifest.reader import loads
from dan.manifest.toml_text import toml_text
from dan.ports.files import Files
from dan.paths.default_path import DEFAULT_PATH


def codex_hooks_record(files: Files, hooks_file: bytes, path: str | Path | None = None) -> str:
    file = Path(files.expanduser(str(path) if path is not None else DEFAULT_PATH))
    data: dict = {}
    if files.exists(file):
        data.update(loads(files.read_text(file)))
    else:
        files.ensure_folder(file.parent)

    codex = data.setdefault("codex", {})
    if not isinstance(codex, dict):
        raise ValueError(f"{file}: [codex] must be a table")
    digest = hashlib.sha256(hooks_file).hexdigest()
    codex["hooks_sha256"] = digest
    files.write_atomic(file, toml_text(data))
    return digest

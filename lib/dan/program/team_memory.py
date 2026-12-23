from pathlib import Path

from dan.adapters.files import LocalFiles
from dan.adapters.net import HttpNet
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.adapters.team_memory_moot import MootTeamMemory
from dan.manifest.memory_backend import MemoryBackend
from dan.model.team import Team
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.files import Files
from dan.ports.team_memory import TeamMemory

_PLUGIN_RECORD = ".claude/plugins/installed_plugins.json"
_BACKEND_FILE = "ledger/memory-backend"


def _saved(files: Files, path: Path) -> str | None:
    return files.read_text(path, errors="replace") if files.exists(path) else None


def _plugin_record(files: Files, user_home: Path) -> str | None:
    try:
        return files.read_text(user_home / _PLUGIN_RECORD, errors="replace")
    except OSError:
        return None


def _create(files: Files, path: Path, backend: str) -> str:
    files.ensure_folder(path.parent)
    lock = path.with_suffix(".lock")
    token = files.lock(lock)
    if token is None:
        raise TeamMemoryError(f"could not lock {lock}")
    try:
        saved = _saved(files, path)
        if saved is not None:
            word = MemoryBackend.word(saved)
            if word is None:
                raise TeamMemoryError(f"invalid memory backend in {path}")
            return word
        files.write_atomic(path, backend + "\n")
        return backend
    finally:
        files.unlock(token)


def team_memory(manifest: Team, manifest_path: str, team_home: Path, user_home: Path) -> TeamMemory:
    key = MemoryBackend.key(manifest, manifest_path)
    files = LocalFiles()
    path = team_home / _BACKEND_FILE
    word = None if key else MemoryBackend.word(_saved(files, path))
    first_pick = key is None and word is None
    present = first_pick and MemoryBackend.plugin_present(_plugin_record(files, user_home))
    backend = MemoryBackend.choose(key, word, present)
    if first_pick:
        backend = _create(files, path, backend)
    memory = TeamMemoryFiles(files, team_home)
    if backend == "files":
        return memory
    team = manifest.get("product") or Path(manifest_path).stem
    return MootTeamMemory(HttpNet(), team, manifest.get("product", ""), memory)

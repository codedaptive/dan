import tomllib
from pathlib import Path

from dan.adapters.central_questions import CentralQuestions
from dan.adapters.files import LocalFiles
from dan.adapters.memory_catalog_toml import TomlMemoryCatalog
from dan.adapters.net import HttpNet
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.adapters.team_memory_moot import MootTeamMemory
from dan.manifest.memory_backend import MemoryBackend
from dan.model.team import Team
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.files import Files
from dan.ports.net import Net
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


def _team_name(manifest: Team, manifest_path: str) -> str:
    return manifest.get("product") or Path(manifest_path).stem


def _url(value: object, key: str, path: str | Path) -> str:
    if not isinstance(value, str) or not value.strip():
        raise TeamMemoryError(f"{key} in {path} must be a non-empty string")
    return value


def team_memory(manifest: Team, manifest_path: str, team_home: Path, user_home: Path, *,
                net: Net | None = None) -> TeamMemory:
    key = MemoryBackend.key(manifest, manifest_path)
    files = LocalFiles()
    path = team_home / _BACKEND_FILE
    word = None if key else MemoryBackend.word(_saved(files, path))
    first_pick = key is None and word is None
    present = first_pick and MemoryBackend.plugin_present(_plugin_record(files, user_home))
    backend = MemoryBackend.choose(key, word, present)
    repo_url = manifest.get("memory", {}).get("repo_url")
    if present:
        _url(repo_url, "[memory] repo_url", manifest_path)
    if first_pick:
        backend = _create(files, path, backend)
    if backend == "files":
        return TeamMemoryFiles(files, team_home)
    url = _url(repo_url, "[memory] repo_url", manifest_path)
    return MootTeamMemory(HttpNet() if net is None else net, _team_name(manifest, manifest_path),
                          manifest.get("product", ""), TeamMemoryFiles(files, team_home), url=url)


def _machine_config(files: Files, machine_toml: Path, section: str) -> dict:
    try:
        memory = tomllib.loads(files.read_text(machine_toml)).get("memory")
    except (OSError, ValueError, RecursionError) as exc:
        raise TeamMemoryError(f"cannot read [memory.{section}] in {machine_toml}: {exc}") from exc
    table = memory.get(section) if isinstance(memory, dict) else None
    if not isinstance(table, dict):
        raise TeamMemoryError(f"expected [memory.{section}] in {machine_toml}")
    return table


def central_memory(team: str, team_home: Path, machine_toml: Path, *,
                   repo_url: str | None, files: Files | None = None, net: Net | None = None) -> TeamMemory:
    if not team or any(map(str.isspace, team)):
        raise TeamMemoryError(f"invalid central team {team!r}")
    if files is None:
        files = LocalFiles()
    central = _machine_config(files, machine_toml, "central")
    if central.get("backend") != "moot":
        raise TeamMemoryError(f'[memory.central] backend in {machine_toml} must be "moot"')
    if "folder" in central:
        raise TeamMemoryError(f"[memory.central] folder in {machine_toml} is refused: central memory is a MOOT")
    url = _url(central.get("url"), "[memory.central] url", machine_toml)
    if repo_url is not None and repo_url.strip().removesuffix("/") == url.strip().removesuffix("/"):
        raise TeamMemoryError(f"[memory.central] url in {machine_toml} must differ from [memory] repo_url")
    return MootTeamMemory(HttpNet() if net is None else net, team, "", CentralQuestions(),
                          url=url, central=True)


def memory_policy(product: str, machine_toml: Path, *, files: Files | None = None) -> TomlMemoryCatalog:
    if not product.strip():
        raise TeamMemoryError(f"[memory.policy] in {machine_toml} requires a non-empty product")
    if files is None:
        files = LocalFiles()
    catalog = _machine_config(files, machine_toml, "policy").get("catalog")
    if not isinstance(catalog, str) or not Path(catalog).is_absolute():
        raise TeamMemoryError(f"[memory.policy] catalog in {machine_toml} must be an absolute path")
    return TomlMemoryCatalog.for_product(files, Path(catalog), product)

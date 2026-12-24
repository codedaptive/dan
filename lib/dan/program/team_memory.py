import tomllib
from pathlib import Path

from dan.adapters.files import LocalFiles
from dan.adapters.memory_catalog_toml import TomlMemoryCatalog
from dan.adapters.net import HttpNet
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.adapters.team_memory_moot import MootTeamMemory
from dan.manifest.memory_backend import MemoryBackend
from dan.model.team import Team
from dan.model.team_memory_error import TeamMemoryError
from dan.ports.files import Files
from dan.ports.memory_catalog import MemoryCatalog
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


def _forbidden(folder: Path, home: Path) -> bool:
    return folder == home or folder.parent == home or folder.is_relative_to(home / "workers")


def _central_folder(files: Files, value: object, user_home: Path, machine_toml: Path) -> Path:
    if not isinstance(value, str) or not Path(value).is_absolute():
        raise TeamMemoryError(f"[memory.central] folder in {machine_toml} must be an absolute path")
    folder = Path(value)
    try:
        resolved = Path(files.realpath(folder))
        if (_forbidden(folder, user_home) or _forbidden(resolved, Path(files.realpath(user_home)))
                or resolved.is_relative_to(files.realpath(user_home / "workers"))):
            raise TeamMemoryError(f"[memory.central] folder in {machine_toml} violates the HOME rule")
    except (OSError, ValueError) as exc:
        raise TeamMemoryError(f"invalid [memory.central] folder in {machine_toml}: {exc}") from exc
    return folder


def central_memory(team: str, team_home: Path, user_home: Path, machine_toml: Path, *,
                   repo_url: str | None, files: Files | None = None, net: Net | None = None) -> TeamMemory:
    if files is None:
        files = LocalFiles()
    central = _machine_config(files, machine_toml, "central")
    match central.get("backend"):
        case "files":
            folder = _central_folder(files, central.get("folder"), user_home, machine_toml)
            return TeamMemoryFiles(files, team_home, central=folder, team_name=team)
        case "moot":
            url = _url(central.get("url"), "[memory.central] url", machine_toml)
            if repo_url is not None and repo_url.strip().removesuffix("/") == url.strip().removesuffix("/"):
                raise TeamMemoryError(f"[memory.central] url in {machine_toml} must differ from [memory] repo_url")
            return MootTeamMemory(HttpNet() if net is None else net, team, "", TeamMemoryFiles(files, team_home),
                                  url=url, central=True)
    raise TeamMemoryError(f'[memory.central] backend in {machine_toml} must be "files" or "moot"')


def memory_policy(product: str, machine_toml: Path, *, files: Files | None = None) -> MemoryCatalog:
    if not product.strip():
        raise TeamMemoryError(f"[memory.policy] in {machine_toml} requires a non-empty product")
    if files is None:
        files = LocalFiles()
    catalog = _machine_config(files, machine_toml, "policy").get("catalog")
    if not isinstance(catalog, str) or not Path(catalog).is_absolute():
        raise TeamMemoryError(f"[memory.policy] catalog in {machine_toml} must be an absolute path")
    return TomlMemoryCatalog.for_product(files, Path(catalog), product)

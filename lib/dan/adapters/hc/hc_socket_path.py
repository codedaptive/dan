from collections.abc import Callable, Mapping
from pathlib import Path


def hc_socket_path(environ: Mapping[str, str], home: Path, uid: int, is_dir: Callable[[Path], bool]) -> Path | None:
    session = environ.get("HC_SESSION")
    if not session:
        return None
    if chosen := environ.get("HC_SOCKET"):
        return Path(chosen)
    if runtime := environ.get("XDG_RUNTIME_DIR"):
        folder = Path(runtime) / "herdr-core"
    elif is_dir(run_user := Path(f"/run/user/{uid}")):
        folder = run_user / "herdr-core"
    else:
        folder = Path(environ.get("XDG_STATE_HOME") or home / ".local/state") / "herdr-core" / session
    return folder / f"{session}.sock"

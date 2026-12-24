from pathlib import Path

from dan.model.errors import GitError, ProcessError
from dan.zone.commit_state import commit_state
from dan.zone.storage import is_file
from dan.zone.wuji_request_dir import wuji_request_dir


def check_request(root: Path, target: str | None, *,
                  ports) -> tuple[str | None, str | None, dict | None, list[str] | None]:
    if ports.env.get("ZONE_CHECK", "1") == "0" or wuji_request_dir(root, ports=ports) is None:
        return None, None, None, None
    commit, clean = commit_state(root, ports=ports)
    if not clean:
        return root.name, None, None, None
    if target is not None or not ports.env.get("ZONE_CHECK_CMD"):
        return root.name, commit, None, None
    base = _request_base(root, ports=ports)
    paths = None if base is None else _own_paths(root, base, ports=ports)
    cctao = None if paths == [] else _cctao(root, ports=ports)
    return root.name, commit, {"base": base, "cctao": cctao}, paths


def _request_base(root, *, ports):
    if ports.request_base is None:
        return None
    try:
        return ports.request_base(root)
    except (GitError, OSError, ValueError, ProcessError):
        return None


def _cctao(root, *, ports):
    try:
        r = ports.proc.run(["cctao", "--version"], cwd=str(root), env=ports.env, stdin=None)
    except ProcessError:
        return None
    return r.text().strip() or None if r.returncode == 0 else None


def _own_paths(root, base, *, ports):
    return sorted(p for p in ports.git.changed_paths(str(root), base, "HEAD") if is_file(root / p, ports=ports))

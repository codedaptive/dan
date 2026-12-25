import re
import sys
from pathlib import Path

from dan.model.errors import JjError, ProcessError
from dan.paths.env_name import env_name
from dan.paths.folder_bytes import folder_bytes
from dan.zone.ports import Ports
from dan.zone.refused_text import refused_text
from dan.zone.usage_error import usage_error

_INDEX_FILES = {".gitignore", "writer.pid", "rebuild.pid", "errors.log", "ccting.lock"}
_INDEX_DATABASE = re.compile(r"ccting[\w.-]*\.db(-wal|-shm|-journal)?")


def _refuse(reason: str) -> int:
    print(f"tingclean: {refused_text(reason)}", file=sys.stderr)
    return 2


def _root_refusal(root: str, ports: Ports) -> str | None:
    if not root:
        return "zone root is empty"
    resolved = ports.files.resolve(root)
    if resolved == Path("/"):
        return "zone root is the filesystem root"
    if resolved != Path(root):
        return f"{root} is not a resolved path"
    try:
        if ports.git.root(root) != str(resolved):
            return f"{root} is not the top of a git worktree"
        if ports.git.root(str(ports.cwd)) != str(resolved):
            return f"{root} is not the checkout zone-tool runs in ({ports.cwd})"
    except JjError as error:
        return str(error)
    return None


def _foreign_entry(names: list[str]) -> str | None:
    return next((name for name in sorted(names)
                 if name not in _INDEX_FILES and not _INDEX_DATABASE.fullmatch(name)), None)


def _uninit_refusal(root: str, ports: Ports) -> str | None:
    ccting = ports.env.get(env_name("CODETEAM_CCTING")) or "ccting"
    try:
        result = ports.proc.run([ccting, "uninit", root], cwd=root, stdin=b"y\n", capture="merged")
    except ProcessError as error:
        return str(error)
    if result.returncode == 0:
        return None
    lines = result.stdout.decode(errors="replace").splitlines()
    return next((line.strip() for line in lines if line.strip()), f"ccting uninit exited {result.returncode}")


def _tingclean(root: str, ports: Ports) -> int:
    if (reason := _root_refusal(root, ports)) is not None:
        return _refuse(reason)
    index = Path(root) / (ports.env.get("CCTING_DIR", "").strip() or ".ccting")
    if ports.files.is_link(index):
        return _refuse(f"{index} is a link; nothing removed")
    if not ports.files.exists(index / "ccting.db"):
        print("tingclean: no index")
        return 0
    if foreign := _foreign_entry(ports.files.list_folder(index)):
        return _refuse(f"{index} holds {foreign}, which is not Ting's index; nothing removed")
    before = folder_bytes(ports.files, [index])[str(index)]
    if (reason := _uninit_refusal(root, ports)) is not None:
        return _refuse(reason)
    print(f"tingclean: freed {before - folder_bytes(ports.files, [index])[str(index)]} bytes")
    return 0


def cmd_tingclean(args: list[str], *, ports: Ports) -> int:
    match args:
        case [root]:
            return _tingclean(root, ports)
        case _:
            usage_error("usage: zone-tool tingclean <zone root>")

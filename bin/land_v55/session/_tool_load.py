"""The loader of the bin tools split into a folder of land_v55/session (rt/, watch_agent/, check_team/, type_all/,
question/, continue_tool/, own/, check_manifests/). Each tool loads this file by path and hands it its own globals."""
import importlib.util
from pathlib import Path


class _Host:
    """A tool's globals as attributes, read and written at each access by the files _tool_load runs."""

    def __init__(self, namespace: dict) -> None:
        self.__dict__ = namespace


def _tool_load(namespace: dict, folder: Path, package: str, names: tuple[str, ...]) -> None:
    """Run each <folder>/<name>.py as a fresh module <package>.<name> whose `host` is the tool's globals (namespace),
    so a name a file reads through host is the one bound there at call time; bind into namespace every name in the
    file's __all__, else <name>."""
    host = _Host(namespace)
    for name in names:
        spec = importlib.util.spec_from_file_location(f"{package}.{name}", folder / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        module.host = host
        spec.loader.exec_module(module)
        for symbol in getattr(module, "__all__", (name,)):
            namespace[symbol] = getattr(module, symbol)

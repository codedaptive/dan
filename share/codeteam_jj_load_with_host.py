"""codeteam_jj_load_with_host: load a Python file by path with a module-level `host` that is a live view of a caller's namespace,
so codeteam_jj can move code into a sibling file that still reads codeteam_jj's names."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import types


class _HostView:
    # A live view, not a copy: tests load codeteam_jj by path under other names and replace _run or _git on that load,
    # and the moved code must reach the replacement. The dict sits in a slot under a name no host attribute uses, so
    # it never shadows one, and reading it goes through the slot, never through __getattr__.
    __slots__ = ("__namespace",)

    def __init__(self, namespace):
        object.__setattr__(self, "_HostView__namespace", namespace)

    def __getattr__(self, name):
        try:
            return self.__namespace[name]
        except KeyError:
            raise AttributeError(name) from None


def codeteam_jj_load_with_host(path: Path, namespace: dict) -> types.ModuleType:
    """Load the file at `path` as a module named after its stem, with `host` set to a live view of `namespace` before
    the file runs, and return it. The module is not registered in sys.modules: codeteam_jj is itself loaded by path
    under many names, and each load needs its own child bound to its own namespace. Raises ImportError when Python
    finds no loader for `path`."""
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"no loader for {path}", path=str(path))
    module = importlib.util.module_from_spec(spec)
    module.host = _HostView(namespace)
    spec.loader.exec_module(module)
    return module

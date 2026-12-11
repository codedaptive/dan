from __future__ import annotations

import importlib.util
from importlib.machinery import SourceFileLoader
from types import ModuleType

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

_LAND = None


def land_module() -> ModuleType:
    """bin/codeteam-land loaded as the module codeteam_land, once per bind; later calls return the same module.

    Loading it is not free: at import codeteam-land sets GIT_SSH_COMMAND and PATH, inserts into sys.path, binds
    land_v55, and may run `launchctl getenv SSH_AUTH_SOCK`. So a caller loads it only when it needs it (plan-check,
    only when a changed file is outside its zone's folders or is a receipt to prove, or when it has findings to
    file)."""
    global _LAND
    if _LAND is None:
        loader = SourceFileLoader("codeteam_land", str(host.TOOL_DIR / "bin" / "codeteam-land"))
        spec = importlib.util.spec_from_loader("codeteam_land", loader)
        _LAND = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_LAND)
    return _LAND

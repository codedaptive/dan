"""Shared, conservative hang decisions for test process trees."""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
import importlib.util
import math
from pathlib import Path


WINDOW_ENV = "CODETEAM_HANG_WINDOW"
CPU_ENV = "CODETEAM_HANG_CPU_PCT"


_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("codeteam_jj_load_with_host", _here / "codeteam_jj_load_with_host.py")
_loader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_loader)
for _stem, _name in (("settings", "settings"), ("hang_watch", "HangWatch")):
    _piece = _loader.codeteam_jj_load_with_host(_here / f"codeteam_hang_{_stem}.py", globals())
    globals()[_name] = getattr(_piece, _name)
del importlib, Path, _here, _spec, _loader, _stem, _name, _piece

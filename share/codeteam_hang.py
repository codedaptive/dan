"""Shared, conservative hang decisions for test process trees."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Mapping
import ctypes
from functools import lru_cache
import importlib.util
import math
from pathlib import Path
import subprocess


WINDOW_ENV = "CODETEAM_HANG_WINDOW"
CPU_ENV = "CODETEAM_HANG_CPU_PCT"


# The rest lives in sibling files, one symbol each except the rusage piece, which holds _rusage_cpu with the ctypes
# reader only it uses, loaded by path so this file still loads by path with share off
# sys.path (zone/tests/test_hang_rule.py does). Each piece reads this module's names through `host`, a live view of
# this namespace, so a name replaced on this module (_rusage_cpu, _process_table ...) reaches the moved code; the
# loader's own names are deleted afterwards, so they are not taken for codeteam_hang's own.
_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("codeteam_jj_load_with_host", _here / "codeteam_jj_load_with_host.py")
_loader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_loader)
for _stem, _names in (
        ("settings", "settings"), ("parse_cputime", "parse_cputime"),
        ("rusage_cpu", "_RusageInfoV2 _MachTimebase _rusage_api _rusage_cpu"), ("process_table", "_process_table parse_process_table"),
        ("tree_cpu", "tree_cpu"), ("hang_watch", "HangWatch")):
    _piece = _loader.codeteam_jj_load_with_host(_here / f"codeteam_hang_{_stem}.py", globals())
    globals().update({_name: getattr(_piece, _name) for _name in _names.split()})
del importlib, Path, _here, _spec, _loader, _stem, _names, _piece

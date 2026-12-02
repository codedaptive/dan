"""Shared launchd bootout waits, bootstrap retries and retiring a job's old-prefix label."""

from dataclasses import dataclass
import importlib.util
from pathlib import Path
import subprocess
import time


# Bootout is asynchronous and an early bootstrap can fail with "5: Input/output error", so the reload polls
# launchctl print every POLL_S until the job is unloaded, and pauses RETRY_S before its one bootstrap retry.
POLL_S = 0.2
RETRY_S = 2.0


# The rest lives in sibling files, one symbol each, loaded by path so this file still loads by path with share off
# sys.path. Each piece reads this module's names through `host`, a live view of this namespace, so subprocess.run and
# time.sleep are read at call time and reinstall calls the retire_old_label, wait_for_bootout and bootstrap bound here.
# Listed in load order: a function annotated with ReinstallResult, or defaulting to a constant, loads after the names it
# uses as it is made, and old_prefix_labels before retire_old_label, which reads it through host. The label prefixes,
# LABEL_PREFIX and OLD_LABEL_PREFIX, are bound here from share/codeteam_runner_jobs.py, which defines them, loaded by
# path through the same loader. The loader's own names are deleted afterwards, so they are not taken for
# codeteam_launchd's own.
_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("codeteam_jj_load_with_host", _here / "codeteam_jj_load_with_host.py")
_loader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_loader)
_piece = _loader.codeteam_jj_load_with_host(_here / "codeteam_runner_jobs.py", globals())
LABEL_PREFIX, OLD_LABEL_PREFIX = _piece.LABEL_PREFIX, _piece.OLD_LABEL_PREFIX
for _stem, _names in (("reinstall_result", "ReinstallResult"), ("launchctl", "_launchctl"),
                      ("wait_for_bootout", "wait_for_bootout"), ("old_prefix_labels", "old_prefix_labels"),
                      ("retire_old_label", "retire_old_label"), ("bootstrap", "bootstrap"), ("reinstall", "reinstall")):
    _piece = _loader.codeteam_jj_load_with_host(_here / f"codeteam_launchd_{_stem}.py", globals())
    globals().update({_name: getattr(_piece, _name) for _name in _names.split()})
del importlib, Path, _here, _spec, _loader, _stem, _names, _piece

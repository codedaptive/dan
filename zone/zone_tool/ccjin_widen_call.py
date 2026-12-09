"""ccjin_widen_call: widen a request folder to the files its named ccjin checks cover, for that run only."""
from collections.abc import Callable
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal

import codeteam_jj
from team_jj_config import team_jj_config
from zone_tool.ccjin_cover_files import ccjin_cover_files
from zone_tool.wuji_request_dir import wuji_request_dir

_STATE = "codeteam-ccjin-widen.json"
_LOCK = "codeteam-ccjin-widen.lock"


def ccjin_widen_call(call: Callable, folder, *, request=None, files=None, widen=None, narrow=None,
                     lock=None) -> Callable:
    """Return new_call(root, words): call(root, words), except for a `run` naming check ids (no "--") when
    request(folder) is true. That run holds lock(folder) (blocking) across: narrowing the paths a state file
    (codeteam-ccjin-widen.json, a JSON list, in the request's git dir) left from an interrupted earlier run; the
    covers of the named ids (call(root, ["checks"])); files(folder, covers), those covers expanded to files at @;
    widen(folder, paths), which adds only the missing ones and returns them, written to the state file; the run; and in
    a finally, also on an exception, KeyboardInterrupt or SIGTERM (turned into KeyboardInterrupt for the run), the
    narrow, then the state file's removal. A failed narrow prints one line and keeps the state file for the next run;
    the run's answer or exception stands.

    A run answering error "not checked out" with "paths" (a list of files or folders ccjin takes in beyond the listed
    covers, such as a top-level file of a covers = "package" check, which `checks` lists with no covers when no
    receipt answers; older ccjin builds send one "path" instead, read as [path]) has those paths widened the same way
    (files(folder, paths), or the paths themselves when that gives nothing) and runs again. The first such answer
    whose widen adds nothing is returned. An error answer to `checks`, or one with no "checks" list, is returned as is:
    nothing widened, no run. A JjError from files or widen answers "broken" (exit 2, reason "request folder not widened
    for the run: <error>") with no further run; the finally still narrows what the state file lists.

    Defaults: request, wuji_request_dir; files, codeteam_jj.file_list at @ kept to ccjin_cover_files; widen,
    codeteam_jj.widen_for_run (records no need, returns only the paths gained); narrow, codeteam_jj.narrow_folder (the
    state's list goes unused). lock, codeteam_jj._exclusive on codeteam-ccjin-widen.lock beside the state file.
    Covers become files, never folders: a whole share/ or v2/ would bring other lanes' files in."""
    folder = Path(folder)
    request = request or _request
    files = files or _files
    widen = widen or _widen
    narrow = narrow or _narrow
    lock = lock or _lock

    def new_call(root, words):
        if words[0] != "run" or "--" in words or not request(folder):
            return call(root, words)
        state = _state_dir(folder) / _STATE
        with lock(folder):
            _narrow_state(state, folder, narrow)
            listed = call(root, ["checks"])
            if "error" in listed or not isinstance(listed.get("checks"), list):
                return listed
            ids = set(words[1:])
            covers = [cover for check in listed["checks"] if check["id"] in ids for cover in check.get("covers", [])]
            try:
                if covers:
                    _widened(state, lambda: widen(folder, files(folder, covers)))
                with _sigterm_interrupts():
                    answer = call(root, words)
                    while (answer.get("error") == "not checked out" and (paths := _refused(answer))
                           and _widened(state, lambda: widen(folder, files(folder, paths) or paths))):
                        answer = call(root, words)
                    return answer
            except _NotWidened as error:
                return {"verb": "run", "error": "broken", "reason": f"request folder not widened for the run: {error}",
                        "exit": 2, "next": ""}
            finally:
                _narrow_state(state, folder, narrow)
    return new_call


class _NotWidened(Exception):
    """A JjError from a widen step, kept apart from any JjError the run itself raises."""


def _widened(state: Path, step: Callable) -> tuple[str, ...]:
    """_record(state, step()); a JjError from step becomes _NotWidened."""
    try:
        return _record(state, step())
    except codeteam_jj.JjError as error:
        raise _NotWidened(error) from error


def _refused(answer: dict) -> list[str]:
    """The paths a "not checked out" answer names: its "paths", else [its "path"], else none."""
    return answer.get("paths") or ([answer["path"]] if answer.get("path") else [])


def _record(state: Path, added) -> tuple[str, ...]:
    """Append the widened paths to the state file, for the finally to narrow; return them."""
    added = tuple(added)
    if added:
        # A leftover a failed narrow kept stays listed beside this run's paths.
        left = json.loads(state.read_text()) if state.exists() else []
        state.write_text(json.dumps([*left, *added]))
    return added


def _narrow_state(state: Path, folder: Path, narrow) -> None:
    if not state.exists():
        return
    try:
        narrow(folder, json.loads(state.read_text()))
    except Exception as error:  # best effort: the run's own answer stands, and the next run tries again
        print(f"zone-tool: could not narrow {folder} back ({error}); the next ccjin run retries it", flush=True)
        return
    state.unlink()


@contextmanager
def _sigterm_interrupts():
    """While held, the SIGTERM handler raises KeyboardInterrupt, so a stopped run reaches the finally that narrows."""
    def interrupt(signum, frame):
        raise KeyboardInterrupt()
    previous = signal.signal(signal.SIGTERM, interrupt)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)


def _request(folder: Path) -> bool:
    return wuji_request_dir(folder) is not None


def _state_dir(folder: Path) -> Path:
    """The request's git dir: new_call and _lock reach it only for a folder _request accepted."""
    return wuji_request_dir(folder)


def _files(folder: Path, covers: list[str]) -> list[str]:
    return ccjin_cover_files(codeteam_jj.file_list(folder, "@", config=team_jj_config(os.environ)), covers)


def _widen(folder: Path, paths: list[str]) -> tuple[str, ...]:
    return codeteam_jj.widen_for_run(folder, paths, config=team_jj_config(os.environ))


def _narrow(folder: Path, paths: list[str]) -> None:
    codeteam_jj.narrow_folder(folder, config=team_jj_config(os.environ))


@contextmanager
def _lock(folder: Path):
    with codeteam_jj._exclusive(_state_dir(folder) / _LOCK):
        yield

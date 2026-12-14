"""ccjin_widen_call: widen a request folder to the files its named ccjin checks cover, for that run only."""
import json
from collections.abc import Callable
from functools import partial
from pathlib import Path

from dan.model.errors import JjError
from dan.paths.sparse import widen_for_run
from dan.zone.ccjin_cover_files import ccjin_cover_files
from dan.zone.storage import locked, write_in_place
from dan.zone.wuji_request_dir import wuji_request_dir

_STATE = "codeteam-ccjin-widen.json"
_LOCK = "codeteam-ccjin-widen.lock"


def ccjin_widen_call(call: Callable, folder, *, request=None, files=None, widen=None, narrow=None,
                     lock=None, ports) -> Callable:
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

    By default Git lists the files at HEAD, Wuji widens and narrows the request, and the file store holds the
    lock beside the state file in the request's Git directory.
    Covers become files, never folders: a whole share/ or v2/ would bring other lanes' files in."""
    folder = Path(folder)
    request = request or partial(_request, ports=ports)
    files = files or partial(_files, ports=ports)
    widen = widen or partial(_widen, ports=ports)
    narrow = narrow or partial(_narrow, ports=ports)

    def new_call(root, words):
        if words[0] != "run" or "--" in words or not request(folder):
            return call(root, words)
        state = wuji_request_dir(folder, ports=ports) / _STATE
        with lock(folder) if lock else locked(state.parent / _LOCK, ports=ports):
            _narrow_state(state, folder, narrow, ports=ports)
            listed = call(root, ["checks"])
            if "error" in listed or not isinstance(listed.get("checks"), list):
                return listed
            ids = set(words[1:])
            covers = [cover for check in listed["checks"] if check["id"] in ids for cover in check.get("covers", [])]
            try:
                if covers:
                    _widened(state, lambda: widen(folder, files(folder, covers)), ports=ports)
                with ports.proc.interrupt_on_term():
                    answer = call(root, words)
                    while (answer.get("error") == "not checked out" and (paths := _refused(answer))
                           and _widened(state, lambda: widen(folder, files(folder, paths) or paths), ports=ports)):
                        answer = call(root, words)
                    return answer
            except _NotWidened as error:
                return {"verb": "run", "error": "broken", "reason": f"request folder not widened for the run: {error}",
                        "exit": 2, "next": ""}
            finally:
                _narrow_state(state, folder, narrow, ports=ports)
    return new_call


class _NotWidened(Exception):
    """A JjError from a widen step, kept apart from any JjError the run itself raises."""


def _widened(state: Path, step: Callable, *, ports) -> tuple[str, ...]:
    """_record(state, step()); a JjError from step becomes _NotWidened."""
    try:
        return _record(state, step(), ports=ports)
    except JjError as error:
        raise _NotWidened(error) from error


def _refused(answer: dict) -> list[str]:
    """The paths a "not checked out" answer names: its "paths", else [its "path"], else none."""
    return answer.get("paths") or ([answer["path"]] if answer.get("path") else [])


def _record(state: Path, added, *, ports) -> tuple[str, ...]:
    """Append the widened paths to the state file, for the finally to narrow; return them."""
    added = tuple(added)
    if added:
        # A leftover a failed narrow kept stays listed beside this run's paths.
        left = json.loads(ports.files.read_text(state)) if ports.files.exists(state) else []
        write_in_place(state, json.dumps([*left, *added]), ports=ports)
    return added


def _narrow_state(state: Path, folder: Path, narrow, *, ports) -> None:
    if not ports.files.exists(state):
        return
    try:
        narrow(folder, json.loads(ports.files.read_text(state)))
    except Exception as error:  # best effort: the run's own answer stands, and the next run tries again
        print(f"zone-tool: could not narrow {folder} back ({error}); the next ccjin run retries it", flush=True)
        return
    ports.files.remove(state)


def _request(folder: Path, *, ports) -> bool:
    return wuji_request_dir(folder, ports=ports) is not None


def _files(folder: Path, covers: list[str], *, ports) -> list[str]:
    return ccjin_cover_files(list(ports.wuji_git.tree(str(folder), "@")), covers)


def _widen(folder: Path, paths: list[str], *, ports) -> tuple[str, ...]:
    return widen_for_run(paths, sparse_paths=partial(ports.wuji_git.sparse_paths, str(folder)),
                         widen=partial(ports.wuji.widen, folder))


def _narrow(folder: Path, paths: list[str], *, ports) -> None:
    ports.wuji.narrow(folder)

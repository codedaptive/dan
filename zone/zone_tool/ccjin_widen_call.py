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

_STATE = "codeteam-ccjin-widen.json"   # not jj's persistent widen record (.jj/codeteam-widen.json), never touched
_LOCK = "codeteam-ccjin-widen.lock"
_GLOB = set("*?")   # jin's only wildcards; [ ] { } are literal there, so _filesets escapes them for jj as [[] []] [{] [}]
_ESCAPE = str.maketrans({"[": "[[]", "]": "[]]", "{": "[{]", "}": "[}]"})


def ccjin_widen_call(call: Callable, folder, *, request=None, files=None, widen=None, narrow=None,
                     lock=None) -> Callable:
    """Return new_call(root, words): call(root, words), except for a `run` naming check ids (no "--") when
    request(folder) is true. That run holds lock(folder) (blocking) across: narrowing the paths a state file
    (codeteam-ccjin-widen.json, a JSON list, in a ccwuji request's git dir, else in <folder>/.jj) left from an
    interrupted earlier run; the covers of the named ids (call(root, ["checks"])); files(folder, covers), those covers
    expanded to files at @; widen(folder, paths), which adds only the missing ones and returns them, written to the
    state file; the run; and in a finally, also on an exception, KeyboardInterrupt or SIGTERM (turned into
    KeyboardInterrupt for the run), the narrow (under jj, of what the state file lists), then its removal. A failed
    narrow prints one line and keeps the state file for the next run; the run's answer or exception stands.

    A run answering error "not checked out" with "paths" (a list of files or folders ccjin takes in beyond the listed
    covers, such as a top-level file of a covers = "package" check, which `checks` lists with no covers when no
    receipt answers; older ccjin builds send one "path" instead, read as [path]) has those paths widened the same way
    (files(folder, paths), or the paths themselves when that gives nothing) and runs again. The first such answer
    whose widen adds nothing is returned.

    Defaults under history "jj": request, codeteam_jj.widen_state; files, codeteam_jj.file_list at @ of the covers
    as filesets; widen, codeteam_jj.widen_folder; narrow, jj sparse set --remove. Under "ccwuji": request,
    wuji_request_dir; files, codeteam_jj.file_list at @ kept to ccjin_cover_files; widen, codeteam_jj.widen_for_run
    (records no need, returns only the paths gained); narrow, codeteam_jj.narrow_folder (the state's list goes
    unused). lock, codeteam_jj._exclusive on codeteam-ccjin-widen.lock beside the state file. Covers become files,
    never folders: a whole share/ or v2/ would bring other lanes' files in."""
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
            ids = set(words[1:])
            covers = [cover for check in call(root, ["checks"])["checks"] if check["id"] in ids
                      for cover in check.get("covers", [])]
            if covers:
                _record(state, widen(folder, files(folder, covers)))
            try:
                with _sigterm_interrupts():
                    answer = call(root, words)
                    while (answer.get("error") == "not checked out" and (paths := _refused(answer))
                           and _record(state, widen(folder, files(folder, paths) or paths))):
                        answer = call(root, words)
                    return answer
            finally:
                _narrow_state(state, folder, narrow)
    return new_call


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
    ccwuji = codeteam_jj.history() == "ccwuji"
    return (wuji_request_dir(folder) if ccwuji else codeteam_jj.widen_state(folder)) is not None


def _state_dir(folder: Path) -> Path:
    return (codeteam_jj.history() == "ccwuji" and wuji_request_dir(folder)) or folder / ".jj"


def _filesets(cover: str) -> list[str]:
    """The jj filesets of one cover, read by jin's rule (SPEC-jin.md): a path, or a glob of its file and its folder.
    jj 0.47.1 reads a bracketed character literally; a backslash escape is a parse error there."""
    path = cover.strip().rstrip("/")
    if _GLOB & set(path):
        glob = path.translate(_ESCAPE)
        return [f'root-glob:"{glob}"', f'root-glob:"{glob}/**"']
    return [f'root:"{path}"']


def _files(folder: Path, covers: list[str]) -> list[str]:
    if codeteam_jj.history() == "ccwuji":   # file_list has no fileset read under ccwuji
        return ccjin_cover_files(codeteam_jj.file_list(folder, "@", config=team_jj_config(os.environ)), covers)
    return codeteam_jj.file_list(folder, "@", config=team_jj_config(os.environ),
                                 filesets=[fileset for cover in covers for fileset in _filesets(cover)])


def _widen(folder: Path, paths: list[str]) -> tuple[str, ...]:
    seam = codeteam_jj.widen_for_run if codeteam_jj.history() == "ccwuji" else codeteam_jj.widen_folder
    return seam(folder, paths, config=team_jj_config(os.environ))


def _narrow(folder: Path, paths: list[str]) -> None:
    if codeteam_jj.history() == "ccwuji":
        codeteam_jj.narrow_folder(folder, config=team_jj_config(os.environ))
        return
    # narrow_folder is ccwuji's only; under jj the narrow runs through codeteam_jj._jj, as land's cmd_zit._narrow does.
    codeteam_jj._jj(["sparse", "set", *(arg for path in paths for arg in ("--remove", path))], folder,
                    team_jj_config(os.environ), None)


@contextmanager
def _lock(folder: Path):
    with codeteam_jj._exclusive(_state_dir(folder) / _LOCK):
        yield

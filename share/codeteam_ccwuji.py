"""codeteam_ccwuji: run one ccwuji verb and read its --json answer, for codeteam_jj.codeteam_ccwuji."""

import importlib.util
import json
import os
from pathlib import Path
import sys
import time

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

_stale_spec = importlib.util.spec_from_file_location(
    "codeteam_stale_index_lock", Path(__file__).resolve().with_name("codeteam_stale_index_lock.py"))
_stale = importlib.util.module_from_spec(_stale_spec)
_stale_spec.loader.exec_module(_stale)

# While another op holds one of Wuji's locks, the call is made again every _LOCK_POLL seconds until the lock frees,
# with one stderr line naming the holder; ccwuji itself waits about 10 s on its op-log lock before refusing.
_LOCK_POLL = 5


def codeteam_ccwuji(args, cwd, *, actor=host.ACTOR, key=None, run=None, wait=True) -> dict:
    """Run `ccwuji <args> --json`, then `--actor <actor>` unless actor is None and `--key <key>` when key is given, in
    cwd, and return ccwuji's answer when it says ok.

    ccwuji runs with the caller's environment, unchanged with wait True; with wait False it adds
    WUJI_FOLDERS_WAIT_SECS=0, so ccwuji refuses a held folders lock at once instead of waiting on it. ccwuji answers
    one JSON object whatever its exit code; an answer with ok false raises JjError naming its verb, outcome and lines,
    with the answer on the error's `answer`; output that is not a JSON object raises JjError with the exit code and
    stderr, and `answer` None, as does a missing cwd or ccwuji binary.

    A refusal because another op holds one of Wuji's locks (_lock_held) ran nothing: with wait True the call is made
    again every 5 seconds until the answer is not such a refusal, and the first such refusal prints one line to stderr
    naming the verb and the lock's holder; ccwuji itself waits about 10 s on its op-log lock before refusing. With wait
    False it raises after that one call. Any other refusal raises at once.

    Before the call, a stale index.lock in a request folder's own worktree gitdir (0 bytes, and lsof finds no
    holder) is removed and named on stderr, so a git call killed part-way there does not refuse every later one."""
    argv = [host.CCWUJI, *args, "--json", *(("--actor", actor) if actor is not None else ()),
            *(("--key", key) if key is not None else ())]
    _stale.remove_stale_index_lock(cwd, host.subprocess.run)
    answer = _ccwuji_once(argv, args, cwd, run, wait)
    if wait and (held := host._lock_held(answer)):
        print(f"ccwuji {answer.get('verb', args[0])}: waiting for a held lock: {held}", file=sys.stderr)
        while host._lock_held(answer):
            time.sleep(_LOCK_POLL)
            answer = _ccwuji_once(argv, args, cwd, run, wait)
    if answer.get("ok") is True:
        return answer
    error = host.JjError(f"ccwuji {answer.get('verb', args[0])} {answer.get('outcome')}: "
                         f"{'; '.join(answer.get('lines', ()))}"
                         + (f"; stderr: {answer['stderr']}" if answer.get("stderr") else ""))
    error.answer = answer
    raise error


def _ccwuji_once(argv, args, cwd, run, wait):
    # One call; ccwuji's answer, a dict whatever it says. Without wait, WUJI_FOLDERS_WAIT_SECS=0 has ccwuji refuse a
    # held folders lock at once rather than wait on it.
    env = {} if wait else {"env": {**os.environ, "WUJI_FOLDERS_WAIT_SECS": "0"}}
    try:
        result = (run or host.subprocess.run)(argv, cwd=str(cwd), capture_output=True, text=True,
                                              stdin=host.subprocess.DEVNULL, **env)
    except FileNotFoundError as error:
        # subprocess raises the same error for a missing cwd as for a missing program.
        if not host.Path(cwd).is_dir():
            raise host.JjError(f"no folder at {cwd}") from error
        raise host.JjError("ccwuji not found") from error
    try:
        answer = json.loads(result.stdout)
    except ValueError:
        answer = None
    if not isinstance(answer, dict):
        raise host.JjError(f"ccwuji {args[0]} exited {result.returncode}: {result.stderr.strip()}")
    if result.stderr and result.stderr.strip():
        answer.setdefault("stderr", result.stderr.strip())
    return answer

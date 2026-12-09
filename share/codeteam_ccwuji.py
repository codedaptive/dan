"""codeteam_ccwuji: run one ccwuji verb and read its --json answer, for codeteam_jj.codeteam_ccwuji."""

import json
import sys
import time

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# While another op holds one of Wuji's locks, the call is made again every _LOCK_POLL seconds until the lock frees,
# with one stderr line naming the holder; ccwuji itself waits about 10 s on its op-log lock before refusing.
_LOCK_POLL = 5


def codeteam_ccwuji(args, cwd, *, config, actor=host.ACTOR, key=None, run=None, wait=True) -> dict:
    """Run `ccwuji <args> --json`, then `--actor <actor>` unless actor is None and `--key <key>` when key is given, in
    cwd, and return ccwuji's answer when it says ok.

    config is taken like the jj calls' and not used: ccwuji reads no jj config, and its environment is the caller's,
    unchanged. ccwuji answers one JSON object whatever its exit code; an answer with ok false raises JjError naming its
    verb, outcome and lines, with the answer on the error's `answer`; output that is not a JSON object raises JjError
    with the exit code and stderr, and `answer` None, as does a missing cwd or ccwuji binary.

    A refusal because another op holds one of Wuji's locks (_lock_held) ran nothing: with wait True the call is made
    again every 5 seconds until the answer is not such a refusal, and the first such refusal prints one line to stderr
    naming the verb and the lock's holder; ccwuji itself waits about 10 s on its op-log lock before refusing. With wait
    False it raises after that one call. Any other refusal raises at once."""
    argv = [host.CCWUJI, *args, "--json", *(("--actor", actor) if actor is not None else ()),
            *(("--key", key) if key is not None else ())]
    answer = _ccwuji_once(argv, args, cwd, run)
    if wait and (held := _lock_held(answer)):
        print(f"ccwuji {answer.get('verb', args[0])}: waiting for a held lock: {held}", file=sys.stderr)
        while _lock_held(answer):
            time.sleep(_LOCK_POLL)
            answer = _ccwuji_once(argv, args, cwd, run)
    if answer.get("ok") is True:
        return answer
    error = host.JjError(f"ccwuji {answer.get('verb', args[0])} {answer.get('outcome')}: "
                         f"{'; '.join(answer.get('lines', ()))}")
    error.answer = answer
    raise error


def _lock_held(answer) -> str | None:
    # The refusal's held-lock line, or None. On ccwuji 0.9.1 folders.lock and join-<zone>.lock answer outcome "busy",
    # exit 4, "the lock <path>/<name>.lock is held by pid N ...; nothing ran", at once; oplog.lock answers outcome
    # "failed", exit 5, "the op log's lock: <path>/oplog.lock is held by pid N ...", after ccwuji's own ~10 s wait.
    if answer.get("ok") is True:
        return None
    return next((line for line in answer.get("lines", ()) if ".lock is held by" in line), None)


def _ccwuji_once(argv, args, cwd, run):
    # One call; ccwuji's answer, a dict whatever it says.
    try:
        result = (run or host.subprocess.run)(argv, cwd=str(cwd), capture_output=True, text=True,
                                              stdin=host.subprocess.DEVNULL)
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
    return answer

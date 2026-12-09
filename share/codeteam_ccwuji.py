"""codeteam_ccwuji: run one ccwuji verb and read its --json answer, for codeteam_jj.codeteam_ccwuji."""

import json
import time

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# While another op holds Wuji's op-log lock, the call is made again every _OPLOG_POLL seconds, at most _OPLOG_CALLS
# calls in all: 30 minutes of sleeps, plus ccwuji's own wait of about 10 s on the lock in each refused call, so up to
# about 90 minutes.
_OPLOG_POLL = 5
_OPLOG_CALLS = 360


def codeteam_ccwuji(args, cwd, *, config, actor=host.ACTOR, key=None, run=None, wait=True) -> dict:
    """Run `ccwuji <args> --json`, then `--actor <actor>` unless actor is None and `--key <key>` when key is given, in
    cwd, and return ccwuji's answer when it says ok.

    config is taken like the jj calls' and not used: ccwuji reads no jj config, and its environment is the caller's,
    unchanged. ccwuji answers one JSON object whatever its exit code; an answer with ok false raises JjError naming its
    verb, outcome and lines, with the answer on the error's `answer`; output that is not a JSON object raises JjError
    with the exit code and stderr, and `answer` None, as does a missing cwd or ccwuji binary.

    A refusal because another op holds Wuji's op-log lock (_oplog_busy) ran nothing: with wait True the call is made
    again every 5 seconds, at most 360 calls in all (30 minutes of sleeps, plus ccwuji's own wait of about 10 s on the
    lock in each refused call: up to about 90 minutes), and the last refusal raises as above; with wait False it
    raises after that one call (which includes ccwuji's wait). Any other refusal raises at once."""
    argv = [host.CCWUJI, *args, "--json", *(("--actor", actor) if actor is not None else ()),
            *(("--key", key) if key is not None else ())]
    answer = _ccwuji_once(argv, args, cwd, run)
    for _ in range(_OPLOG_CALLS - 1 if wait else 0):
        if not _oplog_busy(answer):
            break
        time.sleep(_OPLOG_POLL)
        answer = _ccwuji_once(argv, args, cwd, run)
    if answer.get("ok") is True:
        return answer
    error = host.JjError(f"ccwuji {answer.get('verb', args[0])} {answer.get('outcome')}: "
                         f"{'; '.join(answer.get('lines', ()))}")
    error.answer = answer
    raise error


def _oplog_busy(answer) -> bool:
    # On ccwuji 0.9.1 the refusal is outcome "failed", exit 5, with the line "the op log's lock: <path>/oplog.lock is
    # held by pid N ...", after ccwuji's own wait of about 10 s on the lock; nothing ran.
    return answer.get("ok") is not True and any(
        "oplog.lock" in line and "held by" in line for line in answer.get("lines", ()))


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

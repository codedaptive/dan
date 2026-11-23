"""codeteam_mr: run one mr (Mortar) verb and read its --json answer, for codeteam_jj.codeteam_mr."""

import json

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def codeteam_mr(args, cwd, *, config, actor=host.ACTOR, key=None, run=None) -> dict:
    """Run `mr <args> --json`, then `--actor <actor>` unless actor is None and `--key <key>` when key is given, in cwd,
    and return mr's answer when it says ok.

    config is taken like the jj calls' and not used: mr reads no jj config, and its environment is the caller's,
    unchanged. mr answers one JSON object whatever its exit code; an answer with ok false raises JjError naming its
    verb, outcome and lines, with the answer on the error's `answer`; output that is not a JSON object raises JjError
    with the exit code and stderr, and `answer` None, as does a missing cwd or mr binary."""
    argv = [host.MR, *args, "--json", *(("--actor", actor) if actor is not None else ()),
            *(("--key", key) if key is not None else ())]
    try:
        result = (run or host.subprocess.run)(argv, cwd=str(cwd), capture_output=True, text=True,
                                              stdin=host.subprocess.DEVNULL)
    except FileNotFoundError as error:
        # subprocess raises the same error for a missing cwd as for a missing program.
        if not host.Path(cwd).is_dir():
            raise host.JjError(f"no folder at {cwd}") from error
        raise host.JjError("mr not found") from error
    try:
        answer = json.loads(result.stdout)
    except ValueError:
        answer = None
    if not isinstance(answer, dict):
        raise host.JjError(f"mr {args[0]} exited {result.returncode}: {result.stderr.strip()}")
    if answer.get("ok") is True:
        return answer
    error = host.JjError(f"mr {answer.get('verb', args[0])} {answer.get('outcome')}: "
                         f"{'; '.join(answer.get('lines', ()))}")
    error.answer = answer
    raise error

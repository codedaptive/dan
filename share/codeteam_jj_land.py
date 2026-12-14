"""land: land a squash on integration with ccwuji, moving integration only if the merge is clean, for
codeteam_jj.land."""

from dan.model.history import Refusal

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def land(repo, cwd, integration, squash, message, *, run=None) -> host.Landing:
    """Land the squash on integration and move integration only if clean (SPEC v5.5 §8.1, §14.2).

    `ccwuji land` lands the squash, given as a commit or as the ccwuji change ID (or a unique prefix of one) of a
    squash at refs/wuji/squash/* (_ccwuji_commit), on the integration branch ccwuji is configured with; repo is not
    used; message is only checked non-empty; refs/heads/<integration> is read before the land (a failed read raises
    JjError and lands nothing) and again when a non-conflict land fails, so the JjError says whether integration moved,
    keeping ccwuji's answer. A clean land returns the receipt files ccwuji settled (its answer's `settled`, ccwuji
    0.9.3; none on 0.9.1). A conflict lands nothing and returns the files ccwuji names."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    # ccwuji land takes only a full commit ID.
    commit = host._ccwuji_commit(cwd, squash, run=run)[1]
    ref = ["rev-parse", "--verify", f"refs/heads/{integration}^{{commit}}"]
    try:
        before = host._git(ref, cwd, run=run).stdout.strip()
    except host.JjError as error:
        raise host.JjError(f"integration {integration} could not be read, so nothing was landed: {error}") from error
    try:
        answer = host.codeteam_ccwuji(["land", commit], cwd, run=run)
    except host.JjError as error:
        if error.answer is not None and error.answer.get("outcome") == Refusal.CONFLICT:
            return host.Landing(False, None, tuple(error.answer["files"]), ())
        raise _refusal(error, ref, before, cwd, run) from error
    # ccwuji names no paths a union step resolved, so resolved stays (); 0.9.1's answer has no `settled`.
    return host.Landing(True, answer["integration"], (), (), tuple(answer.get("settled", ())))


def _refusal(error, ref, before, cwd, run):
    """The JjError for a failed land, saying where integration is now by reading it, never from ccwuji's answer."""
    try:
        after = host._git(ref, cwd, run=run).stdout.strip()
        where = (f"integration did not move (still at {before})" if after == before
                 else f"integration moved from {before} to {after}")
    except host.JjError as read_error:
        where = f"integration's position is unknown (was {before}): {read_error}"
    failure = host.JjError(f"{error}; {where}")
    failure.answer = error.answer
    return failure

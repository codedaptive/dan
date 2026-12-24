"""Check movement of integration and base refs across land, back-out and publish."""
from dan.model.errors import JjError, PublishRefused
from dan.model.history import Landing, MergeCheck, Refusal
from dan.model.publish_unmoved import PublishUnmoved

from .origin_moved import origin_moved
from .push_off import push_off


def land(self, repo, cwd, integration, squash, message) -> Landing:
    """Land the squash on integration and move integration only if clean (SPEC v5.5 §8.1, §14.2).

    `ccwuji land` lands the squash, given as a commit or as the ccwuji change ID (or a unique prefix of one) of a
    squash at refs/wuji/squash/* (resolve_revision), on the integration branch ccwuji is configured with; repo is not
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
    commit = self.resolve_revision(cwd, squash)[1]
    ref = f"refs/heads/{integration}^{{commit}}"
    try:
        before = self.git.revision(cwd, ref, verify=True)
    except JjError as error:
        raise JjError(f"integration {integration} could not be read, so nothing was landed: {error}") from error
    try:
        answer = self.wuji.land(cwd, commit)
    except JjError as error:
        if error.answer is not None and error.answer.get("outcome") == Refusal.CONFLICT:
            return Landing(False, None, tuple(error.answer["files"]), ())
        raise _refusal(self, error, ref, before, cwd) from error
    # ccwuji names no paths a union step resolved, so resolved stays (); 0.9.1's answer has no `settled`.
    return Landing(True, answer["integration"], (), (), tuple(answer.get("settled", ())))


def _refusal(self, error, ref, before, cwd):
    """The JjError for a failed land, saying where integration is now by reading it, never from ccwuji's answer."""
    try:
        after = self.git.revision(cwd, ref, verify=True)
        where = (f"integration did not move (still at {before})" if after == before
                 else f"integration moved from {before} to {after}")
    except JjError as read_error:
        where = f"integration's position is unknown (was {before}): {read_error}"
    failure = JjError(f"{error}; {where}")
    failure.answer = error.answer
    return failure


def would_merge(self, cwd, integration, squash, message, *, partners=()) -> MergeCheck:
    """Report whether the squash, with each partner in order, merges onto integration and, if not, the conflicted
    paths; moves no branch.

    `ccwuji would-merge <squash> --with <partner>...` in cwd answers against the integration branch ccwuji is
    configured with (each a full commit ID or a change ID); integration and message are not used. Its `conflict`
    refusal gives the conflicted files, whichever step of the merge conflicted, and any other refusal raises
    JjError."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not squash:
        raise ValueError("a squash revision is required")
    if not message:
        raise ValueError("a merge message is required")
    try:
        self.wuji.would_merge(cwd, squash, tuple(partners))
    except JjError as error:
        # ccwuji answers a conflict as a refusal (ok false, exit 1) that lists the files and the step that conflicted.
        if error.answer is None or error.answer.get("outcome") != Refusal.CONFLICT:
            raise
        return MergeCheck(False, tuple(error.answer["files"]))
    return MergeCheck(True, ())


def reset_integration(self, cwd, integration, origin) -> str:
    """Put integration back on origin after a failed landing (SPEC v5.5 §8.3) and return its commit.

    origin is resolved first, so an origin that does not resolve raises JjError before anything is backed out. Then
    `ccwuji back-out` puts the integration branch ccwuji is configured with back on ccwuji's origin. When back-out
    fails, the JjError says where refs/heads/<integration> is now (or that it could not be read), with ccwuji's
    answer kept. JjError when the commit back-out reports is not origin's: ccwuji backs out to origin, never to a
    position in the middle of a batch."""
    if not integration:
        raise ValueError("an integration revision is required")
    if not origin:
        raise ValueError("an origin revision is required")
    try:
        expected = self.git.revision(cwd, origin)
    except JjError as error:
        raise JjError(f"origin {origin} does not resolve, so nothing was backed out: {error}") from error
    try:
        position = self.wuji.back_out(cwd)["integration"]
    except JjError as error:
        try:
            commit = self.git.revision(cwd, f"refs/heads/{integration}", verify=True)
            failure = JjError(f"{error}; integration is at {commit}")
        except JjError as read_error:
            failure = JjError(f"{error}; integration's position could not be read: {read_error}")
        failure.answer = error.answer
        raise failure from error
    if position != expected:
        raise JjError(f"ccwuji back-out left integration at {position}, not at {origin} ({expected})")
    return position


def publish(self, cwd, base, integration, expected) -> str:
    """Move the base branch to integration only if it is still at expected (SPEC v5.5 §8.4, settled S-1, S-5), and
    return integration's commit.

    The base branch is read with git. cwd's git config codeteam.publishPush decides the push: exactly "false" runs
    `ccwuji publish --no-push`, which moves the local base only, and the remote base is pushed outside this call;
    otherwise `ccwuji publish` runs, which pushes integration to origin and the base ends on it locally.
    PublishRefused before any write when the base is not at expected; when ccwuji refuses because origin's base
    moved (outcome "origin-moved"), PublishRefused carries origin's position from ccwuji's answer ("found"), never
    the local base, or position None with a message saying origin's position is unknown if "found" is missing or
    empty; and after the publish when the base did not end on integration, naming integration's commit. Any other ccwuji refusal raises its JjError unchanged."""
    if not base:
        raise ValueError("a base revision is required")
    if not integration:
        raise ValueError("an integration revision is required")
    if not expected:
        raise ValueError("an expected base commit is required")
    position = self.git.revision(cwd, base)
    if position != expected:
        raise PublishRefused(base, expected, position)
    try:
        self.wuji.publish(cwd, push=not push_off(self, cwd))
    except JjError as error:
        if not (isinstance(error.answer, dict) and error.answer.get("outcome") == "origin-moved"):
            refused = JjError(str(error))
            refused.answer = error.answer
            raise refused from error
        raise origin_moved("publish", base, expected, error.answer) from error
    target = self.git.revision(cwd, integration)
    position = self.git.revision(cwd, base)
    if position != target:
        raise PublishUnmoved(base, expected, position,
                             f"after ccwuji publish, base {base} is at {position}, not on {integration} ({target})")
    return target

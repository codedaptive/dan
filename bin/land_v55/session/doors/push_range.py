from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def push_range(wt, tgt, lane):
    """The lane commits a push-up squashes: those since the lane's last push-up, not every lane commit
    exchange lacks. A push-up's squash leaves no ancestry back to the lane, so `tgt..HEAD` reached the
    lane's whole history (R-303 follow-up, Kong pk-ledger-absent-s195: 37 old Request/Worktree trailers
    and a Squashes list going back to the lane's start). The last push point is the lane's merge of its
    own latest squash on tgt (push-up merges tgt into the lane right after)."""
    last = ""
    for rec in host.out(wt, "log", tgt, "-50", "--format=%H%x00%B%x01", "--fixed-strings", "--grep", f"Lane: {lane}").split("\x01"):
        sha, _, body = rec.strip().partition("\x00")
        if sha and host.re.search(rf"^Lane:[ \t]*{host.re.escape(lane)}[ \t]*$", body, host.re.M):
            last = sha
            break
    if last:
        path = host.out(wt, "rev-list", "--first-parent", "--ancestry-path", "--reverse", f"{last}..HEAD").split()
        if path:
            return [f"^{path[0]}", "HEAD", f"^{tgt}"]
    return [f"{tgt}..HEAD"]

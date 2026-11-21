# exchange_reverts: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

REVERT_SUBJECT = re.compile(r"^revert\((?P<zone>[^)]+)\): take (?P<sha>[0-9a-f]{7,40}) off exchange")


def exchange_reverts(team, ex):
    """[(revert sha, zone, reverted sha)] for the commits on exchange, not on integration before adopt (or anywhere
    on exchange's first-parent line after it), that took unfinished work off exchange before the move (moot R-343:
    subject `revert(<zone>): take <sha> off exchange ...`; [land] revert_pattern overrides)."""
    rx = re.compile(team.c("revert_pattern", REVERT_SUBJECT.pattern))
    out_ = []
    for line in out(team.repo, "log", "--first-parent", "--format=%H %s", ex, "-n", "400").splitlines():
        sha, subj = line.split(" ", 1)
        m = rx.match(subj)
        if m:
            out_.append((sha, m["zone"], m["sha"]))
    return out_

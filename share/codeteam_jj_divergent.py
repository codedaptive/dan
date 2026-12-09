"""Divergent: the error for a squash whose change has more than one visible commit, for codeteam_jj.Divergent. It
stays for land_v55's divergent_move_error, which catches it, until land's lane drops it.

Divergent names a copy safe to drop only when its caller passes one (`safe`); its message then gives the interdiff to
check and the command that drops it. With none, its message says to abandon neither copy and wait for the squash to
publish."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


class Divergent(host.JjError):
    def __init__(self, change_id, commits, retry="squash", safe=None):
        self.change_id = change_id
        self.commits = tuple(commits)
        # The command to run again once the change is whole: codeteam-land squash for rework and the zone moves,
        # squash-withdraw for withdraw, fix-folder for current_commit's default.
        self.retry = retry
        # The commit ID safe to drop, or None when every copy may be held (by origin, an approval or a landing).
        self.safe = safe
        if safe is None:
            hint = ("abandon neither copy (one may be approved or under a landing); wait for the squash to publish, "
                    f"then run {retry} again")
        else:
            published = ", ".join(commit for commit in self.commits if commit != safe)
            hint = (f"{published} is published and {safe} is the zone's copy, safe to drop once "
                    f"`jj interdiff --name-only --from {published} --to {safe}` is empty: drop it with "
                    f"`codeteam-land <manifest> drop-zone-copy <zone> {change_id}`, which moves the zone bookmark and the work above it onto {published} first, "
                    f"then run {retry} again")
        super().__init__(f"change {change_id} is divergent: commits {', '.join(self.commits)}; nothing moved: {hint}")


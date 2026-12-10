from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def delete_github_copies(repo: str, b: str, go_remote: bool, go_backup: bool) -> tuple[bool, bool]:
    """Delete branch b's GitHub copies for sweep_landed_branches and drop_request_branches: its refs/heads
    copy when go_remote, its refs/backup/<b> copy (S-23) when go_backup (b = branches/<x> deletes
    refs/backup/branches/<x>; b = req/<zone>/rwt-<name> deletes refs/backup/req/<zone>/rwt-<name>). Returns
    (go_remote, go_backup) for the copies now gone; a failed delete says why and keeps that copy."""
    if go_remote:
        gone = host.subprocess.run(["git", "-C", repo, "push", "-q", "origin", "--delete", b], capture_output=True,
                                   text=True)
        if gone.returncode:
            host.say_line(f"kept {b} on GitHub: deleting it there failed ({host.git_error_line(gone)})")
            go_remote = False
    if go_backup:
        gone = host.subprocess.run(["git", "-C", repo, "push", "-q", "origin", "--delete", f"refs/backup/{b}"],
                                   capture_output=True, text=True)
        if gone.returncode:
            host.say_line(f"kept {b} on GitHub: deleting refs/backup/{b} there failed ({host.git_error_line(gone)})")
            go_backup = False
    return go_remote, go_backup

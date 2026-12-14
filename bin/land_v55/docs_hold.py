"""docs_hold: the release's wait for the docs queue, [land] docs_hold (SPEC v5.5 §26 step 5)."""
from __future__ import annotations

host: object

_HOLDS = ("never", "promote", "publish")


def docs_hold(team: Team, sha: str) -> None:
    """Refuse (exit 5) a docs_hold other than never, promote or publish. With promote or publish, exit 3 while a
    pending docs job's commit is sha or an ancestor of it; a review fix job or a commit git does not know holds
    nothing. Release moves candidate and main together, so either value holds it."""
    hold = (team.m.get("land") or {}).get("docs_hold", "never")
    if hold not in _HOLDS:
        host.die(f"release refused: [land] docs_hold = {hold!r} is not one of {', '.join(_HOLDS)}", host.REFUSED)
    if hold == "never":
        return
    waiting = [str(job["id"]) for job in host.docs_queue_module().pending_docs_jobs(team.root)
               if job.get("kind") != "fix"
               and host.git(team.repo, "merge-base", "--is-ancestor", job["commit"], sha, check=False).returncode == 0]
    if waiting:
        host.die(f"release {sha} waits: docs jobs {', '.join(waiting)} at or before it are not done "
                 f"(docs_hold = {hold}); release again once the docs queue reaches it", host.GATE)

from dan.landing.validation.target import PromotionRefused
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def _pending(ports: LandingPorts, team: LandingTeam, commit: str) -> list[str]:
    git = ports.git_history
    repo = str(team.repo)
    return [str(job["id"]) for job in ports.docs_queue().pending_docs_jobs(team.root)
            if job.get("kind") != "fix" and (oid := git.verified_commit(repo, job["commit"]))
            and git.is_ancestor(repo, oid, commit)]


def wait_for_docs(ports: LandingPorts, team: LandingTeam, commit: str, step: str, develop: str) -> str:
    hold = team.m.get("land", {}).get("docs_hold", "never")
    if hold not in ("never", "promote", "publish"):
        raise PromotionRefused(f"Invalid docs_hold {hold!r}; expected never, promote or publish.")
    if hold != step:
        return commit
    announced = False
    while jobs := _pending(ports, team, commit):
        if not announced:
            ports.output(f"Waiting for docs jobs {', '.join(jobs)} in {team.root / 'land' / 'docs-queue.jsonl'}.")
            announced = True
        ports.clock.sleep(30)
    if step == "publish":
        return commit
    for row in ports.git_history.log(str(team.repo), (develop,), exclude=(commit,), first_parent=True, reverse=True):
        if not row.message.startswith("docs: "):
            break
        commit = row.oid
    return commit

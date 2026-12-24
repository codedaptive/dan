import dan.landing.landing.documentation as landing_documentation
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

DOCS_SUBJECT = "docs: follow squash "


def docs_seat_refusal(ports: LandingPorts, team: Team, subjects: list[str], made) -> str | None:
    if not subjects:
        return "the request has no commits of its own"
    if not all(subject.startswith(DOCS_SUBJECT) for subject in subjects):
        return f"a commit's subject does not start with `{DOCS_SUBJECT.strip()}`"
    commit = made.commit_id
    if not landing_documentation.comment_only_squash(ports, team, commit):
        return "the squash is not comment-only"
    if not ports.history.would_merge(team.repo, team.integration, commit, f"would-merge check {made.change_id}").clean:
        return "the squash does not merge onto integration cleanly"
    return None

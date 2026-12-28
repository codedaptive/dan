import sys
from argparse import Namespace

from dan.model.errors import JjError
from dan.ports.session import Session
from dan.runtime.git import git
from dan.runtime.team import Team


def cmd_publish(session: Session, t: Team, args: Namespace) -> None:
    candidate = git(session.ports, t.repo, "rev-parse", "--verify", "-q", "candidate^{commit}", check=False)
    if candidate.returncode:
        sys.exit("Cannot publish: the candidate branch is missing.")
    sha = candidate.stdout.strip()
    land = session.ports.land_module()
    refusals = land.publish_refusals(land.Team(t.manifest, create=False), "main", "candidate")
    if refusals:
        for line in refusals:
            print(line, file=session.ports.stdout())
        sys.exit(1)
    try:
        answer = land.promote(t.repo, "main", sha)
    except JjError as error:
        sys.exit(str(error))
    if answer.get("outcome") not in ("promoted", "pushed"):
        out = session.ports.stdout()
        print(f"Held {sha[:12]}: promote {answer.get('outcome')}, {answer.get('branch')} not moved to "
              f"{answer.get('to')} (pushed {answer.get('pushed')})", file=out)
        for line in answer.get("lines") or ():
            print(line, file=out)
        sys.exit(1)
    print(f"Published {sha[:12]} to main", file=session.ports.stdout())

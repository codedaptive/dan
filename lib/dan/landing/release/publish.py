from dan.landing.validation.target import PromotionRefused
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam

from .docs_wait import wait_for_docs
from .move_branch import move_branch
from .open_security import open_security
from .package_version import package_version
from .publish_result import PublishResult
from .release_branches import release_branches
from .release_builds import ReleaseBuilds
from .release_publisher import ReleasePublisher


def publish(ports: LandingPorts, team: LandingTeam, release_builds: ReleaseBuilds,
            release_publisher: ReleasePublisher) -> PublishResult:
    branches = release_branches(ports, team)
    git = ports.git_history
    repo = str(team.repo)
    candidate = git.verified_commit(repo, f"refs/heads/{branches.candidate}")
    wait_for_docs(ports, team, candidate, "publish", branches.develop)
    before = git.verified_commit(repo, f"refs/heads/{branches.main}")
    if git.is_ancestor(repo, candidate, before):
        version = package_version(ports, team.repo, candidate)
        if version:
            release_publisher.clear_prerelease(team.repo, f"v{version}")
        return PublishResult(False, before, before, version)
    if not git.is_ancestor(repo, before, candidate):
        raise PromotionRefused(f"Cannot fast-forward {branches.main} to {candidate}.")
    findings = open_security(ports, team, before, candidate)
    if findings:
        details = "; ".join(f"{item['id']} severity {item['severity']} at {item['where']} in {item['zone']}"
                            for item in findings)
        raise PromotionRefused(f"Open security findings block publication: {details}.")
    version = package_version(ports, team.repo, candidate)
    if version is not None:
        build = release_builds.release_build(team.repo, candidate)
        if build.state != "passed":
            raise PromotionRefused(f"Release build {build.run} is {build.state}.")
    move_branch(ports, team.repo, branches.main, before, candidate)
    if version:
        release_publisher.clear_prerelease(team.repo, f"v{version}")
    return PublishResult(True, before, candidate, version)

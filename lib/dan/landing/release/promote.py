from pathlib import Path

from dan.landing.validation.target import PromotionRefused
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam

from .allowed_next import allowed_next
from .candidate_prerelease import candidate_prerelease
from .develop_passed import develop_passed
from .docs_wait import wait_for_docs
from .hotfix_tested import HotfixTested
from .last_release import last_release
from .move_branch import move_branch
from .package_version import package_version
from .promote_result import PromoteResult
from .release_branches import release_branches
from .version import Version


def _check_version(ports: LandingPorts, repo: Path, target: str, main: str, candidate: str) -> None:
    text = package_version(ports, repo, target)
    if text is None:
        return
    version = Version.parse(text)
    if version is None:
        raise PromotionRefused(f"Package version {text!r} is not a release number.")
    last = last_release(ports, repo, main)
    pre = candidate_prerelease(ports, repo, main, candidate)
    if pre and version == pre.version:
        raise PromotionRefused(f"Pre-release {pre.name} already uses this version.")
    allowed = allowed_next(last.version if last else None, pre.version if pre else None)
    base = pre if pre and (last is None or pre.version > last.version) else last
    if version not in allowed:
        raise PromotionRefused(f"Version {version} cannot follow {base.name if base else 'no release yet'}; "
                               f"choose from {', '.join(map(str, allowed))}.")


def promote(ports: LandingPorts, team: LandingTeam, commit: str, *,
            hotfix: HotfixTested | None = None) -> PromoteResult:
    branches = release_branches(ports, team)
    repo = str(team.repo)
    git = ports.git_history
    oid = git.verified_commit(repo, commit)
    if not oid:
        raise PromotionRefused(f"{commit} is not a commit.")
    develop = f"refs/heads/{branches.develop}"
    if not git.is_ancestor(repo, oid, develop):
        raise PromotionRefused(f"{oid} is not on {branches.develop}.")
    if hotfix is not None:
        if not hotfix.hotfix_tested(team.repo, oid):
            raise PromotionRefused(f"{oid} lacks a passing hotfix-tested record.")
    elif not develop_passed(ports, team, oid):
        raise PromotionRefused(f"{oid} lacks a passing G9 validate-run.")
    target = wait_for_docs(ports, team, oid, "promote", develop)
    before = git.verified_commit(repo, f"refs/heads/{branches.candidate}")
    if git.is_ancestor(repo, target, before):
        ports.output(f"{branches.candidate} already holds {target}.")
        return PromoteResult(False, before, before)
    if not git.is_ancestor(repo, before, target):
        raise PromotionRefused(f"Cannot fast-forward {branches.candidate} to {target}.")
    _check_version(ports, team.repo, target, f"refs/heads/{branches.main}", before)
    move_branch(ports, team.repo, branches.candidate, before, target)
    return PromoteResult(True, before, target)

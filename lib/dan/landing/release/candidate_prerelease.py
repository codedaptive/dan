from pathlib import Path

from dan.ports.landing import LandingPorts

from .release_tag import ReleaseTag


def candidate_prerelease(ports: LandingPorts, repo: Path, main: str, candidate: str) -> ReleaseTag | None:
    git = ports.git_history
    local = git.refs(str(repo), ("refs/tags/",), merged=candidate)
    refs = set(local.items())
    if git.has_remote(str(repo), "origin"):
        remote = git.remote_refs(str(repo), "origin", ("refs/tags/*",))
        refs.update((ref, remote.get(ref + "^{}", oid)) for ref, oid in remote.items() if not ref.endswith("^{}"))
    best = None
    for ref, oid in refs:
        tag = ReleaseTag.from_ref(ports, repo, ref, oid)
        if not tag or (best and best.version >= tag.version):
            continue
        if git.is_ancestor(str(repo), tag.commit, candidate) and not git.is_ancestor(str(repo), tag.commit, main):
            best = tag
    return best

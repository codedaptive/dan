from dan.model.errors import GitError


def commit_own_base(folder, info, boundary, git):
    if "joined" in info:
        return boundary
    zone = info.get("zone")
    if not isinstance(zone, str) or not zone:
        zone = folder.parent.name
    ref = f"refs/heads/zone/{zone}"
    repo = str(folder)
    try:
        bases = git.merge_bases(repo, "HEAD", ref, first=True)
    except GitError:
        return boundary
    if not bases or bases[0] == boundary:
        return boundary
    merge = bases[0]

    def ancestor(older, newer):
        try:
            return git.is_ancestor(repo, older, newer)
        except GitError:
            return None

    if ancestor("HEAD", ref) or (ancestor(boundary, "HEAD") and ancestor(boundary, merge) is False):
        return boundary
    return merge

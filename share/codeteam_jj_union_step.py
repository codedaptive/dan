"""_union_step: resolve with the union tool every conflicted path git marks union, for codeteam_jj._union_step."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _union_step(repo, cwd, revision, config, run):
    # Resolve with the union tool every conflicted path git marks union; return (resolved, the rest), in jj's order.
    # cwd is a folder's root and every folder mirrors the repository's layout, so jj's paths are git's paths in repo.
    listed = host._conflict_lines(cwd, revision, config, run)
    candidates = [path for path, description in listed if description == host._UNION_CANDIDATE]
    union = set(host.union_paths(repo, candidates, config=config, run=run))
    resolved = tuple(path for path, _ in listed if path in union)
    for path in resolved:
        host._jj(["resolve", "-r", revision, "--tool", "union", path], cwd, config, run)
    return resolved, tuple(path for path, _ in listed if path not in union)

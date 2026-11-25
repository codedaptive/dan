"""_squashed_ancestors: a request's commits whose changes its zone's squash already carries, for codeteam_jj.join.

A squash folds `jj duplicate` copies of the zone's joined commits into a new commit and keeps the originals any
working copy sits on, so a request folder opened before the squash still sits on them. jj records each copy's
original as its predecessor, so the squash's evolog lists the originals' change IDs; a request commit with one of
those change IDs (the original, or a replay of it by an earlier join) is work the zone already holds. Only the
zone's last squash record is read: a folder still open on an earlier, already-published squash's originals gets
nothing dropped and is rebased as before."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _squashed_ancestors(repo, request_folder, request, zone, config, run) -> list[str]:
    """The commit IDs in `::request ~ ::zone` whose change the zone's recorded squash carries, in log order."""
    recorded = host._recorded(host._zone_file(repo, host.SQUASH_PREFIX, zone))
    if not recorded:
        return []
    candidates = [line.split() for line in host._log(
        request_folder, f"::{request} ~ ::{zone}", 'change_id ++ " " ++ commit_id ++ "\\n"', config, run).splitlines()
        if line.strip()]
    if not candidates:
        return []
    # change_id() lists every visible commit of a divergent change, where a bare change ID fails on one.
    squashes = host._log(request_folder, f"change_id({recorded})", host._LIST_COMMITS, config, run).split()
    carried = {change for squash in squashes for change in host._jj(
        ["evolog", "-r", squash, "--no-graph", "-T", 'commit.change_id() ++ "\\n"'],
        request_folder, config, run).stdout.split()}
    return [commit for change, commit in candidates if change in carried]

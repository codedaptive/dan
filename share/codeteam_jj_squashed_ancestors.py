"""_squashed_ancestors: a request's commits whose work its zone already carries, for codeteam_jj.join.

A request folder is cut from the zone tip, and a squash, a land merge or a rebase-join rewrites zone commits off the
zone afterwards, so `::request ~ ::zone` can hold commits the zone already carries in another form. A commit there is
dropped when the zone carries that exact version rewritten (its commit ID is a predecessor, in the evolog, of a zone
commit since the cut: a squash's duplicate copy, a land merge, a rebase-join copy) or when a squash carried its change
(its change ID is on the zone's carried list, codeteam_jj_carried). That includes the request's own commits joined
earlier and since squashed or absorbed: the zone's successor is the accepted form, and replaying it would apply it
twice (SPEC v5.5 :65: only the request's own commits are rebased). A rewrite that took only part of a commit (no
codeteam verb makes one) would still drop all of it.

A same-change amend makes a new commit ID that no zone evolog holds, so it is kept and replayed. The carried list
matches by change ID, so an amend of a change a squash carried is dropped. A squash withdrawn before the zone kept a
carried list is in no list (withdraw's metaedit gives it a new change ID); a folder that replays from one is recut.
The carried list is never written from the walk."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _squashed_ancestors(repo, request_folder, request, zone, config, run) -> list[str]:
    """The commit IDs in `::request ~ ::zone`, in log order, whose commit ID the zone holds rewritten (_rewritten) or
    whose change ID is on the zone's carried list (_carried). Every call reads the list, then walks the zone with one
    evolog call and one log call; the candidates are logged only when either set is non-empty. No bound on when the
    folder was cut is needed, since only commits the zone does not already hold are considered."""
    carried = set(host._carried(repo, request_folder, zone, config, run))
    rewritten = _rewritten(request_folder, request, zone, config, run)
    if not carried and not rewritten:
        return []
    candidates = [line.split() for line in host._log(
        request_folder, f"::{request} ~ ::{zone}", 'change_id ++ " " ++ commit_id ++ "\\n"', config, run).splitlines()
        if line.strip()]
    return [commit for change, commit in candidates if commit in rewritten or change in carried]


def _rewritten(request_folder, request, zone, config, run) -> set[str]:
    # The predecessor commit IDs of every zone commit since the cut, less those commits themselves (each evologs to
    # its own commit ID first). jj evolog takes a revset, so one call covers the whole set.
    since_cut = f"::{zone} ~ ::{request}"
    versions = host._jj(["evolog", "-r", since_cut, "--no-graph", "-T", 'commit.commit_id() ++ "\\n"'],
                        request_folder, config, run).stdout.split()
    return set(versions) - set(host._log(request_folder, since_cut, host._LIST_COMMITS, config, run).split())

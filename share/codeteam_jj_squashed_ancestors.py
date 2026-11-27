"""_squashed_ancestors: a request's commits whose work its zone already carries, for codeteam_jj.join.

A request folder is cut from the zone tip, and a squash, a land merge or a rebase-join rewrites zone commits off the
zone afterwards, so `::request ~ ::zone` can hold commits the zone already carries in another form. A commit there is
dropped when it is an exact version the zone carries, or was rebased from one with no new content and the same
message. The exact versions are the predecessors, in the evolog, of the zone's commits since the cut (a squash's
duplicate copy, a land merge, a rebase-join copy) and the commit IDs on the zone's carried list (codeteam_jj_carried).
A commit rebased from one is reached from it through evolog entries that each have an empty inter-diff and the
predecessor's message, such as an earlier conflicted join's rebase of the folder. That includes the request's own
commits joined earlier and since squashed or absorbed: the zone's successor is the accepted form, and replaying it
would apply it twice (SPEC v5.5 :65: only the request's own commits are rebased). A rewrite that took only part of a
commit (no codeteam verb makes one) would still drop all of it.

An amend in the folder of a carried commit, of its content or its message (an entry with a non-empty inter-diff or a
new description), is the request's own and is kept and rebased. Withdraw's metaedit keeps the squash's evolog link,
so a withdrawn squash's originals are dropped by the walk while its commit, or a rewrite of it, stays in ::zone, and
by their commit IDs on the list in any case. A change-ID-only line on the list drops nothing by itself. The carried
list is never written from the walk."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# One line per evolog entry: the commit, how many files its inter-diff touches (0 for a rebase, a conflicted one
# included), and the commit IDs, joined by ",", of its predecessors with the same description (none for a describe).
_EVOLUTION = ('commit.commit_id() ++ " " ++ self.inter_diff().files().len() ++ " " ++ '
              'self.predecessors().filter(|p| p.description() == commit.description()).map(|p| p.commit_id())'
              '.join(",") ++ "\\n"')


def _squashed_ancestors(repo, request_folder, request, zone, config, run) -> list[str]:
    """The commit IDs in `::request ~ ::zone`, in log order, that are an exact version the zone carries (_rewritten,
    or on the zone's carried list, _carried) or were rebased from one with no new content and the same message. Every
    call reads the list, then walks the zone with one evolog call and one log call; only when the zone carries an
    exact version, one more log call reads the candidates and one more evolog call their evolution. No bound on when
    the folder was cut is needed, since only commits the zone does not already hold are considered."""
    exact = {commit for _, commit in host._carried(repo, request_folder, zone, config, run) if commit}
    exact |= _rewritten(request_folder, request, zone, config, run)
    if not exact:
        return []
    candidates_revset = f"::{request} ~ ::{zone}"
    candidates = [line.split()[1] for line in host._log(
        request_folder, candidates_revset, 'change_id ++ " " ++ commit_id ++ "\\n"', config, run).splitlines()
        if line.strip()]
    dropped = _rebased_only(request_folder, candidates_revset, exact, config, run)
    return [commit for commit in candidates if commit in dropped]


def _rewritten(request_folder, request, zone, config, run) -> set[str]:
    # The predecessor commit IDs of every zone commit since the cut, less those commits themselves (each evologs to
    # its own commit ID first). jj evolog takes a revset, so one call covers the whole set.
    since_cut = f"::{zone} ~ ::{request}"
    versions = host._jj(["evolog", "-r", since_cut, "--no-graph", "-T", 'commit.commit_id() ++ "\\n"'],
                        request_folder, config, run).stdout.split()
    return set(versions) - set(host._log(request_folder, since_cut, host._LIST_COMMITS, config, run).split())


def _rebased_only(request_folder, revset, exact, config, run) -> set[str]:
    # exact, plus every commit the revset's evolog reaches from it through entries with an empty inter-diff and the
    # same description. Only those steps are kept, so an entry that changed content or message stops every path
    # through it.
    rebases = {}
    for line in host._jj(["evolog", "-r", revset, "--no-graph", "-T", _EVOLUTION],
                         request_folder, config, run).stdout.splitlines():
        commit, files, *predecessors = line.split()
        if files == "0":
            rebases[commit] = predecessors[0].split(",") if predecessors else []
    dropped = set(exact)
    grown = True
    while grown:
        reached = {commit for commit, before in rebases.items()
                   if commit not in dropped and any(predecessor in dropped for predecessor in before)}
        dropped |= reached
        grown = bool(reached)
    return dropped

"""_move_refusal: the files a zone must resolve before its move onto origin may go ahead (SPEC v5.5 §9 step 3), for
codeteam_jj._move_refusal."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

_ROW = 'commit_id ++ " " ++ change_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'
# A path with a segment starting .jjconflict- is jj's conflict, materialised and committed as ordinary files.
_MARKERS = ('root-glob:"**/.jjconflict-*" | root-glob:"**/.jjconflict-*/**"',)


def _rows(folder, revset, config, run):
    lines = host._log(folder, revset, _ROW, config, run).splitlines()
    return [line.split() for line in reversed(lines) if line.strip()]


def _marker(path):
    segments = path.split("/")
    cut = next(index for index, segment in enumerate(segments) if segment.startswith(".jjconflict-"))
    return "/".join(segments[:cut + 1])


def _refusal(repo, folder, rows, config, run):
    # rows run oldest first. A marker path is named once, under the oldest commit whose tree holds it.
    found, seen = {}, set()
    for commit, _, state in rows:
        conflicted = host._conflicted_paths(folder, commit, config, run) if state == "conflicted" else ()
        markers = dict.fromkeys(_marker(path) for path in
                                host.file_list(repo, commit, config=config, run=run, filesets=_MARKERS))
        fresh = tuple(path for path in markers if path not in seen)
        seen.update(fresh)
        if conflicted or fresh:
            found[commit] = (*conflicted, *fresh)
    return found


def _move_refusal(repo, folder, work, config, run):
    # Returns {commit ID: paths to resolve}, oldest commit first; empty when the move may go ahead. The moved set is
    # what `rebase -s roots(work)` moves, checked as it is now: a commit jj already marks conflicted, or a tree that
    # holds a .jjconflict-* path, refuses the move. Conflicts the move itself would bring are not checked here: the
    # move goes ahead and jj records them in the commits that hold them.
    return _refusal(repo, folder, _rows(folder, f"roots({work})::", config, run), config, run)

"""_move_refusal: the files a zone must resolve before its move onto origin may go ahead (SPEC v5.5 §9 step 3), for
codeteam_jj._move_refusal."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

_ROW = 'commit_id ++ " " ++ change_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'
# A path with a segment starting .jjconflict- is jj's conflict, materialised and committed as ordinary files.
_MARKERS = ('root-glob:"**/.jjconflict-*" | root-glob:"**/.jjconflict-*/**"',)
# jj duplicate names each copy in one "Duplicated <old short commit> as <summary>" line, oldest first, on stderr; this
# summary makes it "<change ID> <commit ID>" (checked on jj 0.47.1).
_SUMMARY = ("--config", 'templates.commit_summary="change_id ++ \\" \\" ++ commit_id"')
_DUPLICATED = r"^Duplicated (\S+) as (\S+) \S+$"


def _rows(folder, revset, config, run):
    lines = host._log(folder, revset, _ROW, config, run).splitlines()
    return [line.split() for line in reversed(lines) if line.strip()]


def _marker(path):
    segments = path.split("/")
    cut = next(index for index, segment in enumerate(segments) if segment.startswith(".jjconflict-"))
    return "/".join(segments[:cut + 1])


def _refusal(repo, folder, rows, key, config, run):
    # rows run oldest first; key(commit, change) names the commit reported. A marker path is named once, under the
    # oldest commit whose tree holds it.
    found, seen = {}, set()
    for commit, change, state in rows:
        conflicted = host._conflicted_paths(folder, commit, config, run) if state == "conflicted" else ()
        markers = dict.fromkeys(_marker(path) for path in
                                host.file_list(repo, commit, config=config, run=run, filesets=_MARKERS))
        fresh = tuple(path for path in markers if path not in seen)
        seen.update(fresh)
        if conflicted or fresh:
            found[key(commit, change)] = (*conflicted, *fresh)
    return found


def _duplicates(lines, rows, output):
    # Each copy's change ID -> the original commit it copies; anything but one line per moved commit raises.
    originals = [[commit for commit, _, _ in rows if commit.startswith(short)] for short, _ in lines]
    if len(lines) != len(rows) or any(len(match) != 1 for match in originals) or \
            len({match[0] for match in originals}) != len(rows):
        raise host.JjError(f"cannot match jj duplicate's copies to the moved commits: {output!r}")
    return {change: match[0] for (_, change), match in zip(lines, originals)}


def _trial(repo, folder, origin, moved, rows, config, run):
    # The moved commits copied onto origin and settled as the move would settle them; the zone itself is not rewritten,
    # and the copies are abandoned whatever happens.
    result = host._jj(["duplicate", "-r", moved, "-o", origin, *_SUMMARY], folder, config, run)
    lines = host.re.findall(_DUPLICATED, result.stderr, host.re.MULTILINE)
    copies = " | ".join(change for _, change in lines)
    try:
        keys = _duplicates(lines, rows, result.stderr.strip())
        host._settle_moved(repo, folder, copies, config, run)
        return _refusal(repo, folder, _rows(folder, copies, config, run), lambda _, change: keys[change], config, run)
    finally:
        if copies:
            host._jj(["abandon", copies], folder, config, run)


def _move_refusal(repo, folder, origin, work, config, run):
    # Returns {original commit ID: paths to resolve}, oldest commit first; empty when the move may go ahead. The moved
    # set is what `rebase -s roots(work)` moves. Its commits are checked as they are, then, only when those are clean,
    # as they would be on origin, through a trial copy. A trial and not `jj op restore`: every lane's jj operations
    # share one op log, so restoring an earlier operation would undo other lanes' work.
    moved = f"roots({work})::"
    rows = _rows(folder, moved, config, run)
    if not rows:
        return {}
    found = _refusal(repo, folder, rows, lambda commit, _: commit, config, run)
    return found or _trial(repo, folder, origin, moved, rows, config, run)

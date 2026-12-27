"""Create request, zone and integration folders, with bounded path batches."""
import os
from pathlib import Path

from dan.model.errors import JjError
from dan.paths.argv import argv_batches


def add_request_folder(self, repo, zone_folder, folder, name, zone, paths, *, lock=None,
                       wait=True) -> None:
    """Make a request folder from the zone holding paths, with a folder standing for its files when paths hold every
    file the zone's tree has under it.

    zone is the zone's revision, or a list of revisions; with a list the folder sits on a new merge of them. A
    landing-set member's merge parents are the zone's commit, then each partner zone's (SPEC v5.5 §17 step 2).
    The folder is made by `ccwuji folder request <zone> <name> <folder> --paths <paths...>` (the paths that fit one
    argv; see below) in repo, on ccwuji's own branch req/<zone>/<name>, with `--with <partner>` for each partner zone
    of a list in order; zone_folder and lock are not used.

    When paths do not fit one argv (argv_batches gives more than one batch), `folder request` takes the first batch
    and each remaining path is added in order with its own `ccwuji need` in the folder. A need whose answer says
    "git could not be run" is run once more (a repeat need is safe: ccwuji answers already-done); when the repeat
    fails the same way, the folder is removed with `ccwuji folder remove <folder> --drop` in repo and JjError is raised
    naming the path, the folder and the git error, saying the folder was removed. If that remove fails too, the
    JjError names the path, the git error and the remove's error, and says the folder is still there. Any other
    need failure is not retried and raises JjError naming the path and saying the folder was made and holds the
    paths before it, so a caller can tell that from a failed `folder request`. Every such JjError carries the
    failed need's `answer`. wait is passed to `folder request` and to every need (Wuji: True waits out a
    held Wuji lock, False raises at the first refusal).

    For a single zone, paths are first collapsed against the zone's tree (one `git ls-tree` of zone as given; when
    that read fails, paths go as given): see _collapse. With partners there is no read.
    """
    self.wuji.require_version(repo)
    # codeteam's zone bookmarks are zone/<z>; ccwuji names the zone <z> (its branch is refs/heads/zone/<z>).
    own, *partners = [each.removeprefix("zone/") for each in ([zone] if isinstance(zone, str) else zone)]
    if not partners:
        try:
            paths = _collapse(paths, self.file_list(repo, zone if isinstance(zone, str) else zone[0]))
        except (JjError, OSError, ValueError):  # ValueError: a tree path git gives that is not UTF-8
            pass  # an unread tree only means the paths go uncollapsed
    first, *rest = argv_batches(paths) or [[]]
    # No codeteam lock is held here (lock is unused), so waiting on a held Wuji lock never holds one of codeteam's.
    self.wuji.request_folder(repo, own, name, folder, tuple(first), partners=tuple(partners), wait=wait,
                             version_checked=True)
    for path in (path for batch in rest for path in batch):
        _need(self, repo, folder, path, wait=wait)


def _collapse(paths, tree) -> list:
    """paths with every folder whose files in tree the paths all cover (a path covers a file equal to it or under
    it) standing in for them, the topmost such folder winning so a parent takes in its collapsed children; a path
    under a folder the paths list is dropped. Order is stable: a folder takes the place of its first listed member,
    and repeats go. Root files never collapse, and a path tree does not hold (no file at or under it) keeps its own
    place even under a collapsed folder. One pass over tree, so a list of thousands of paths over thousands of files
    stays cheap."""
    keys = {}
    for path in paths:
        keys.setdefault(path.rstrip("/"), path)
    tree, files, covered = set(tree), {}, {}
    for file in tree:
        parts = file.split("/")
        heads = ["/".join(parts[:end]) for end in range(1, len(parts))]
        hit = file in keys or any(head in keys for head in heads)
        for head in heads:
            files[head] = files.get(head, 0) + 1
            covered[head] = covered.get(head, 0) + hit
    full = {head for head, count in files.items() if covered[head] == count}
    kept = {}
    for key in keys:
        parts = key.split("/")
        held = key in files or key in tree
        # The topmost folder above (or at) key that is listed, or that collapses when tree holds key, replaces key.
        top = next(head for end in range(1, len(parts) + 1)
                   if (head := "/".join(parts[:end])) in keys or held and head in full)
        kept.setdefault(top, keys.get(top, top))
    return list(kept.values())


def _git_not_run(error) -> bool:
    return error.answer is not None and any("git could not be run" in line for line in error.answer.get("lines", ()))


def _need(self, repo, folder, path, *, wait) -> None:
    """Add path with `ccwuji need`, once more when git could not be run; raise JjError as add_request_folder says."""
    def need():
        self.wuji.need(folder, (path,), wait=wait)
    try:
        try:
            need()
        except JjError as error:
            if not _git_not_run(error):
                raise
            need()
    except JjError as error:
        if _git_not_run(error):
            _remove_and_raise(self, repo, folder, path, error, wait=wait)
        raised = JjError(f"ccwuji need {path} failed after the folder {folder} was made; it holds the paths "
                              f"before {path}: {error}")
        raised.answer = error.answer
        raise raised from error


def _remove_and_raise(self, repo, folder, path, error, *, wait) -> None:
    """Remove the folder after git could not be run twice for path's need, and raise JjError saying so."""
    try:
        self.wuji.remove(repo, folder, drop=True, wait=wait)
    except JjError as removing:
        raised = JjError(f"ccwuji need {path} failed twice because git could not be run: {error}; removing the "
                              f"folder then failed: {removing}; the folder is still at {folder}")
    else:
        raised = JjError(f"ccwuji need {path} failed twice because git could not be run: {error}; the folder "
                              f"{folder} was removed")
    raised.answer = error.answer
    raise raised from error


def add_zone_folder(self, repo, folder, name, zone, paths, *, lock=None, wait=True) -> None:
    if not isinstance(zone, str):
        raise JjError(f"add_zone_folder {', '.join(zone)}: landing sets wait for Wuji's landing on integration and "
                      "combined integration tests")
    if not zone.startswith("zone/"):
        self.git.add_worktree(repo, str(folder), zone)
        return
    self.wuji.zone_folder(repo, zone.removeprefix("zone/"), folder, wait=wait)


def fix_folder(self, repo, parent, revision, paths, *, lock=None) -> tuple[str, str, Path, str]:
    """Create fix-<change[:12]> under parent and return (change, commit, folder, name).

    The unique squash at refs/wuji/squash/* or refs/wuji/request-squash/*/* identifies
    the zone. The folder starts at that zone's tip, and commit is the folder's HEAD.
    An existing folder raises JjError. lock is unused."""
    change, _ = self.current_commit(repo, revision)
    name = "fix-" + change[:12]
    folder = Path(parent) / name
    if self.files.exists(folder):
        raise JjError(f"fix folder {folder} exists")
    zone, _, _ = self.squash_by_change(repo, change)
    self.add_request_folder(repo, None, folder, name, f"zone/{zone}", paths)
    return change, self.git.revision(folder, "HEAD"), folder, name


def remove_folder(self, cwd, name: str | None = None, *, folder: str | Path | None = None, zone: str | None = None,
                  request: str | None = None) -> str:
    if name is not None:
        if folder is not None or zone is not None or request is not None:
            raise ValueError("provide either a name or folder, or both zone and request")
        return _remove_named(self, cwd, name)
    named = folder is not None and Path(folder) != Path("")
    if named and zone is None and request is None:
        target = os.path.realpath(os.path.join(cwd, folder))
        matches = [tree.path for tree in self.git.worktrees(cwd) if os.path.realpath(tree.path) == target]
    elif folder is None and zone and request:
        if not zone.strip() or _malformed(request):
            raise ValueError(f"malformed zone {zone!r} or request {request!r}")
        target = f"refs/heads/req/{zone}/{request}"
        matches = [tree.path for tree in self.git.worktrees(cwd) if tree.branch == target]
    else:
        raise ValueError("provide either folder or both zone and request")
    if len(matches) != 1:
        raise JjError(f"expected one worktree for {folder if folder is not None else target}; "
                      f"found {', '.join(matches) or 'none'}")
    found, = matches
    self.wuji.remove(cwd, Path(found))
    return found


def _malformed(name: str) -> bool:
    return not name.strip() or "/" in name


def _remove_named(self, cwd, name: str) -> str:
    if _malformed(name):
        raise ValueError(f"malformed request folder name {name!r}")
    found = [tree.path for tree in self.git.worktrees(cwd) if tree.branch
             and tree.branch.startswith("refs/heads/req/") and tree.branch.endswith(f"/{name}")]
    if len(found) > 1:
        raise JjError(f"request folder {name} is held by more than one zone: {', '.join(found)}")
    if not found:
        raise JjError(f"expected one worktree for request folder {name}; found none")
    self.wuji.remove(cwd, Path(found[0]))
    return found[0]

"""prune_reused_trees: the watchdog's prune of superseded cargo output in the landing tool's long-lived clones.

A landing clone (land/itest, land/validate) is built in again and again and never cleaned, so its deps folders keep
every old copy of every crate (stale_copies) and its incremental folders keep the sessions of builds long gone. Both
are pruned at any free space once a day old (CUTOFF_S), and never in a clone with a build queued or running or one a
live Stage 5 or 6 run holds.
"""
from pathlib import Path
from dan.buildq.artifacts import empty_trash, children, directory, newest_write, real_dir, stale_copies
from dan.manifest import reader
from dan.timefmt.stamp import Stamp, stamp


# A day: a copy neither written nor read, or an incremental folder not written, that long belongs to no build in use.
CUTOFF_S = 86400
OUTPUTS = ("target", "cargo-target")


def _real_dirs(folder, fs):
    """The real folders (not symlinks) in folder, sorted; none when it is not a real folder or cannot be listed."""
    if not real_dir(folder, fs):
        return []
    try:
        return sorted(p for p in children(folder, fs) if real_dir(p, fs))
    except OSError:
        return []


def _guards(m, q, queued_trees, runs_from, held_by, fs):
    """(busy trees, held clones, the hold names: the stems of m and of its runners' manifest, and "*") for m's team,
    its builds read from q and, when its runners run another checkout's tool, from that checkout's queue too. None
    when that queue is missing: with it unread, a clone with a build queued there cannot be told from an idle one."""
    elsewhere = runs_from(m.stem)
    queues = [Path(q)] + ([elsewhere[0] / "run" / "queue"] if elsewhere else [])
    if not directory(queues[-1], fs):
        return None
    names = {m.stem, "*"} | ({Path(elsewhere[1]).stem} if elsewhere else set())
    busy = set().union(*(queued_trees(x) for x in queues))
    held = set().union(*(held_by(x.parent / "restart" / "stages") for x in queues))
    return busy, held, names


def _victims(tree, cutoff, fs):
    """(old copies, old incremental folders) in each profile of tree's cargo output folders."""
    copies, folders = [], []
    for profile in (p for out in OUTPUTS for p in _real_dirs(tree / out, fs)):
        copies += stale_copies(profile / "deps", cutoff, fs)
        folders += [f for f in _real_dirs(profile / "incremental", fs) if newest_write(f, fs) <= cutoff]
    return copies, folders


def _size(path, fs):
    """lstat bytes of path, or of every file under it when it is a real folder."""
    paths = fs.walk_files(path) if real_dir(path, fs) else [path]
    return sum(fs.info(p, follow=False).size for p in paths)


def _take(path, trash, label, dry_run, fs):
    """(path's bytes, whether it went to trash) once it is removed: a file unlinked, a folder moved to trash as label.
    A dry run removes nothing and says what would go. None when it fails."""
    try:
        size, folder = _size(path, fs), real_dir(path, fs)
        if dry_run:
            return size, False
        if folder:
            fs.ensure_folder(trash)
            fs.move_atomic(path, trash / label)
        else:
            fs.remove(path)
        return size, folder
    except OSError:
        return None


def _prune_tree(tree, trash, now, dry_run, fs):
    """(files, copies, incremental folders, bytes, whether trash got anything) removed from tree."""
    copies, folders = _victims(tree, now - CUTOFF_S, fs)
    label = f"{stamp(now, Stamp.TICKET)}-{tree.name}"
    files = n_copies = n_folders = freed = n = 0
    trashed = False
    for entries in copies:
        taken = 0
        for path in entries:
            n += 1
            got = _take(path, trash, f"{label}-{n}-{path.name}", dry_run, fs)
            if got is not None:
                taken, freed, trashed = taken + 1, freed + got[0], trashed or got[1]
        files, n_copies = files + taken, n_copies + (taken > 0)
    for folder in folders:
        n += 1
        got = _take(folder, trash, f"{label}-{n}-incremental-{folder.name}", dry_run, fs)
        if got is not None:
            n_folders, freed, trashed = n_folders + 1, freed + got[0], trashed or got[1]
    return files, n_copies, n_folders, freed, trashed


def _idle(tree, kind, guards, fs):
    """Whether the clone tree may be pruned: a real folder with no build queued or running and no live hold on it, a
    hold (a manifest path or "*") matching by its path's stem, the team name (Path("*").stem is "*")."""
    busy, held, names = guards
    return (str(fs.resolve(tree)) not in busy and not names & {Path(name).stem for name, k in held if k == kind}
            and real_dir(tree, fs))


def _prune_team(m, q, queued_trees, runs_from, clones, held_by, now, dry_run, ports):
    """(one line per landing clone of m's team pruned, the team's root when its .trash got a folder, else None); no
    lines when the manifest cannot be read or a queue it needs is missing (_guards)."""
    try:
        cfg = ports.files.read_manifest(m)
    except (OSError, ValueError):
        return [], None
    root = ports.expand(Path(reader.landing_root(cfg, m.stem)))
    fs = ports.files
    guards = _guards(m, q, queued_trees, runs_from, held_by, fs)
    if guards is None:
        return [], None
    lines, trashed_root = [], None
    for kind, tree in sorted(clones(cfg, root).items()):
        if not _idle(tree, kind, guards, fs):
            continue
        files, copies, folders, freed, trashed = _prune_tree(tree, root / ".trash", now, dry_run, fs)
        trashed_root = root if trashed else trashed_root
        if not files + folders:
            continue
        verb, tail = ("would prune", "bytes") if dry_run else ("pruned", "bytes freed")
        line = f"{verb} {tree}: {files} files in {copies} old copies, {folders} incremental folders, {freed} {tail}"
        ports.emit(f"{stamp(now, Stamp.LOG)} {line}")
        lines.append(line)
    return lines, trashed_root


def prune_reused_trees(manifests, q, queued_trees, runs_from, clones, held_by, now=None, dry_run=False,
                       *, ports) -> list[str]:
    """For each team, prunes old copies and incremental folders (_victims) in each landing clone (clones) that has no
    build queued or running (queued_trees) and that no live Stage 5 or 6 run holds (held_by), then empties each
    root's .trash that received a folder in the background. Prints and returns one line per clone pruned; dry_run
    removes, moves and starts nothing and says what it would prune. When q is not a folder it removes nothing and
    reads no manifest. q is read with ~ expanded."""
    q = ports.expand(q)
    if not directory(q, ports.files):
        return []
    now = ports.clock.now() if now is None else now
    results = [_prune_team(m, q, queued_trees, runs_from, clones, held_by, now, dry_run, ports) for m in manifests]
    for root in sorted({root for _, root in results if root is not None}):
        empty_trash(root, ports.proc)
    return [line for lines, _ in results for line in lines]

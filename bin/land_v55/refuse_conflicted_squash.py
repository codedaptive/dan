from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def refuse_conflicted_squash(zone: str, folder: Path, origin: str, key: str, cfg: Path) -> None:
    """Die (exit 2) when a commit in origin..key, the tip included, is conflicted, or the tip's tree holds a
    .jjconflict-* path (CONFLICT_FILES; SPEC v5.5 §7 step 1), so squash makes nothing from conflicted work. The message
    names each conflicted commit, oldest first, with its conflicted files (the tip's .jjconflict-* paths under the
    tip's commit ID), then the fold from the oldest conflicted commit when the tip is clean (fold_hint). Under history
    "ccwuji" it makes no call."""
    jj = host.codeteam_jj
    if jj.history() == "ccwuji":
        return
    # log lists newest first; the message names them oldest first.
    commits = jj._log(folder, f"conflicts() & ({origin}..{key})", 'commit_id ++ "\\n"', cfg, None).split()[::-1]
    files = {commit: [path for path, _ in jj._conflict_lines(folder, commit, cfg, None)] for commit in commits}
    if markers := jj.file_list(folder, key, config=cfg, filesets=host.CONFLICT_FILES):
        files.setdefault(jj._log(folder, key, "commit_id", cfg, None).strip(), []).extend(markers)
    if not files:
        return
    listed = "; ".join(f"{commit}: {', '.join(paths)}" for commit, paths in files.items())
    hint = host.fold_hint(folder, key, commits[0], cfg) if commits else None
    host.die(f"squash {zone}: conflicts to resolve in {listed}{f'; {hint}' if hint else ''}", host.CONFLICT)

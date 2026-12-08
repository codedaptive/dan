from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def fold_commits(folder: Path, name: str, revs: str, tip_rev: str, cfg: Path, squash: str | None) -> None:
    """Fold the conflicted commits of revs, from the oldest one jj marks conflicted, into the tip (tip_rev, read in
    folder), keeping the tip's message and tree (SPEC v5.5 §9 step 3, "Conflicts a later commit already resolves").
    Die before any write: exit 2 when the tip is conflicted or its tree holds a .jjconflict-* path, naming the files;
    exit 5 when no commit of revs is conflicted, or when squash (a zone's squash out, a change ID) is among the
    commits the fold would rewrite; exit 3 while another folder's working copy sits on them, naming the folders.
    After the fold, exit 1 when the new tip's tree differs from the old one or the new tip is conflicted. Prints one
    line naming the count folded and the new tip."""
    jj = host.codeteam_jj
    tip, conflicted = jj._log(folder, tip_rev, 'commit_id ++ " " ++ conflict', cfg, None).split()
    files = [path for path, _ in jj._conflict_lines(folder, tip, cfg, None)] if conflicted == "true" else []
    files += jj.file_list(folder, tip, config=cfg, filesets=host.CONFLICT_FILES)
    if files:
        host.die(f"fold {name}: the tip {tip} has conflicts to resolve first: {', '.join(files)}", host.CONFLICT)
    # log lists newest first, so the oldest conflicted commit is the last line.
    commits = jj._log(folder, f"conflicts() & ({revs})", 'commit_id ++ "\\n"', cfg, None).split()
    if not commits:
        host.die(f"fold {name}: nothing to fold: no conflicted commit in {revs}")
    oldest = commits[-1]
    try:
        jj._refuse_open_folders(folder, f"{oldest}::", name, cfg, None)
    except jj.FoldersOpen as e:
        host.die(f"fold {name}: folders open on the commits it would rewrite: {', '.join(e.folders)}; "
                 "fold once they have joined", host.GATE)
    if squash and jj._log(folder, f"change_id({squash}) & ({oldest}::{tip})", "commit_id", cfg, None).strip():
        host.die(f"fold {name}: its squash out {squash} is among the commits the fold would rewrite; fold once it "
                 "has landed or been withdrawn")
    sources = f"({oldest}::{tip}-) & ({revs})"
    count = len(jj._log(folder, sources, 'commit_id ++ "\\n"', cfg, None).split())
    # -u keeps the tip's message; without it jj opens an editor to combine the descriptions.
    jj._jj(["squash", "--from", sources, "--into", tip, "-u"], folder, cfg, None)
    new, conflicted = jj._log(folder, tip_rev, 'commit_id ++ " " ++ conflict', cfg, None).split()
    if paths := jj._jj(["diff", "--from", tip, "--to", new, "--name-only"], folder, cfg, None).stdout.split():
        host.die(f"fold {name}: the folded tip {new} differs from {tip} in: {', '.join(paths)}", 1)
    if conflicted == "true":
        host.die(f"fold {name}: the folded tip {new} is conflicted", 1)
    print(f"fold {name}: folded {count} commits into {new}")

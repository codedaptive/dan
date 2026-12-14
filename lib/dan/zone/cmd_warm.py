"""zone-tool warm: copy-on-write clone of the exchange build cache into this worktree."""
import sys
from pathlib import Path

from dan.model.errors import ProcessError
from dan.zone.storage import children, is_dir


def cmd_warm(args, *, ports):
    """Copy-on-write clone of the exchange build cache into this worktree."""
    src = dst_rel = None
    it = iter(args)
    for a in it:
        if a == "--from":
            src = next(it)
        elif a == "--target":
            dst_rel = next(it)
    if not src:
        sys.exit("usage: zone-tool warm --from <exchange worktree> [--target <dir, default target>]")
    dst_rel = dst_rel or "target"
    source = Path(src) / dst_rel
    root = Path(ports.git.root(str(ports.cwd)))
    dest = root / dst_rel
    if ports.files.exists(dest):
        print(f"warm: {dest} already present")
        return 0
    if not is_dir(source / "debug", ports=ports):
        # The lane's worktree often holds no build (its leads build in their own trees), and a cold start compiles
        # everything a build script makes: vendored OpenSSL took an hour for a moot lead on 2026-11-06 at load 170.
        # Take the freshest build among this lane's other worktrees, then exchange's (Bob, 2026-11-06).
        cands = [p_ / dst_rel for p_ in children(root.parent, ports=ports) if is_dir(p_, ports=ports) and p_ != root]
        if ports.env.get("CODETEAM_EXCHANGE"):
            cands.append(Path(ports.expand(ports.env["CODETEAM_EXCHANGE"])) / dst_rel)
        built = [c for c in cands if is_dir(c / "debug", ports=ports)]
        if not built:
            print(f"warm: nothing to clone at {source}, nor in this lane's other worktrees or exchange")
            return 0
        best = max(built, key=lambda c: ports.files.info(c / "debug").mtime)
        print(f"warm: {source} has no build; taking the freshest one, {best}")
        source = best
    flag = ["-c"] if ports.system == "Darwin" else ["--reflink=auto"]
    result = ports.proc.run(["cp", *flag, "-R", str(source), str(dest)], capture="inherit", env=ports.env, stdin=None)
    if result.returncode:
        raise ProcessError(f"cp exited {result.returncode}")
    if ports.system == "Darwin":
        # Build output is rebuildable; keep it out of Time Machine.
        ports.proc.run(["tmutil", "addexclusion", str(dest)], env=ports.env)
    print(f"warm: cloned {source} -> {dest}")
    return 0

"""zone-tool warm: copy-on-write clone of the exchange build cache into this worktree."""
import os
import platform
import subprocess
import sys
from pathlib import Path

from zone_tool.top import top


def cmd_warm(args):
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
    dest = top() / dst_rel
    if dest.exists():
        print(f"warm: {dest} already present")
        return 0
    if not (source / "debug").is_dir():
        # The lane's worktree often holds no build (its leads build in their own trees), and a cold start compiles
        # everything a build script makes: vendored OpenSSL took an hour for a moot lead on 2026-11-06 at load 170.
        # Take the freshest build among this lane's other worktrees, then exchange's (Bob, 2026-11-06).
        cands = [p_ / dst_rel for p_ in top().parent.iterdir() if p_.is_dir() and p_ != top()]
        if os.environ.get("CODETEAM_EXCHANGE"):
            cands.append(Path(os.path.expanduser(os.environ["CODETEAM_EXCHANGE"])) / dst_rel)
        built = [c for c in cands if (c / "debug").is_dir()]
        if not built:
            print(f"warm: nothing to clone at {source}, nor in this lane's other worktrees or exchange")
            return 0
        best = max(built, key=lambda c: (c / "debug").stat().st_mtime)
        print(f"warm: {source} has no build; taking the freshest one, {best}")
        source = best
    flag = ["-c"] if platform.system() == "Darwin" else ["--reflink=auto"]
    subprocess.run(["cp", *flag, "-R", str(source), str(dest)], check=True)
    if platform.system() == "Darwin":
        # Build output is rebuildable; keep it out of Time Machine.
        subprocess.run(["tmutil", "addexclusion", str(dest)], capture_output=True)
    print(f"warm: cloned {source} -> {dest}")
    return 0

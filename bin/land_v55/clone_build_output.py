from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# Where codeteam's tools build at a tree's root: swift-test-xcode's DerivedData; cargo-target, which codeteam-slot
# sets as CARGO_TARGET_DIR only in a CODETEAM_CARGO_TARGET=1 team.
CLONED_DIRS = ("DerivedData", "cargo-target")


def clone_build_output(zone_folder: Path, folder: Path) -> None:
    """Clone each of CLONED_DIRS that is a folder in zone_folder and absent in folder, with clonefile(2).

    clonefile never copies: it fails across volumes or where the volume cannot clone, which `cp -c` would answer with
    a full copy (man cp). So a folder's build output takes no new space until written, or the folder starts without
    it. A clone that fails is removed, quietly; without libc's clonefile nothing is cloned. When a clone succeeds,
    byte-identical files in folder (outside the build-output, VCS and node_modules folders source_mtimes skips) then
    take zone_folder's mtimes, so where zone_folder's own build is current, the cloned output is not older than them.
    """
    try:
        clonefile = host.ctypes.CDLL(None, use_errno=True).clonefile
    except (OSError, AttributeError):
        return
    cloned = False
    for name in CLONED_DIRS:
        src, dst = zone_folder / name, folder / name
        if not src.is_dir() or dst.exists():
            continue
        if clonefile(host.os.fsencode(str(src)), host.os.fsencode(str(dst)), 0) == -1:
            host.shutil.rmtree(dst, ignore_errors=True)  # dst was absent before: whatever is there the clone made
        else:
            cloned = True
    if cloned:
        host.source_mtimes(zone_folder, folder)

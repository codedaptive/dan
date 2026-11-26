# warm_clone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# After a clone succeeds, the unchanged sources in dest take src's mtimes (source_mtimes): a fresh checkout stamps every
# source newer than the cloned build output, and cargo then rebuilds every crate (moot slow#31 cause 2).

def warm_clone(src, dest):
    cloned = False
    for d in WARM_DIRS:
        s = Path(src) / d
        if s.is_dir() and not (Path(dest) / d).exists():
            cp = subprocess.run(["cp", "-c", "-R", str(s), str(Path(dest) / d)], capture_output=True)
            cloned |= cp.returncode == 0
    if cloned:
        source_mtimes(src, dest)

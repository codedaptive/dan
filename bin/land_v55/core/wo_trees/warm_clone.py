# warm_clone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def warm_clone(src, dest):
    for d in WARM_DIRS:
        s = Path(src) / d
        if s.is_dir() and not (Path(dest) / d).exists():
            subprocess.run(["cp", "-c", "-R", str(s), str(Path(dest) / d)], capture_output=True)

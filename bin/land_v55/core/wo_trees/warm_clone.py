# warm_clone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def warm_clone(src, dest, dirs=WARM_DIRS):
    for name in dirs:
        s, d = Path(src) / name, Path(dest) / name
        if s.is_dir() and not d.exists():
            # An APFS clone, never a plain copy. It fails where the volume cannot clone or src and dest are on
            # different volumes; cp may have made part of d by then, so d (absent before) is removed, quietly.
            if subprocess.run(["cp", "-c", "-R", str(s), str(d)], capture_output=True).returncode:
                shutil.rmtree(d, ignore_errors=True)

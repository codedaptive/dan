# warm_clone: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
import ctypes


def warm_clone(src, dest, dirs=WARM_DIRS):
    # macOS's clonefile(2) clones a whole folder in one call and never copies: it fails (EXDEV, ENOTSUP) across
    # volumes or where the volume cannot clone, which `cp -c` would answer with a full copy. Without clonefile (off
    # macOS) nothing is cloned. The git cut's warm clone of land/itest goes through here too.
    try:
        clonefile = ctypes.CDLL(None, use_errno=True).clonefile
    except (AttributeError, OSError):
        return
    for name in dirs:
        s, d = Path(src) / name, Path(dest) / name
        if s.is_dir() and not d.exists() and clonefile(os.fsencode(str(s)), os.fsencode(str(d)), 0) == -1:
            shutil.rmtree(d, ignore_errors=True)   # absent before the call: whatever is there now, the clone made

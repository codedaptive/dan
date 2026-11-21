"""_api: CoreFoundation and CoreServices through ctypes, with their cache _API, for codeteam_tm._api."""

host: object  # a live view of share/codeteam_tm.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_tm's behalf

# The cache lives here, beside the one function that writes it: `global` in a loaded piece names this module, and
# host is a read-only view, so codeteam_tm's own _API stays the None it was bound to at load.
_API = None


def _api():
    """CoreFoundation and CoreServices through ctypes, loaded once; None where they cannot be loaded."""
    global _API
    if _API is None:
        try:
            cf = host.ctypes.CDLL(host.ctypes.util.find_library("CoreFoundation"))
            cs = host.ctypes.CDLL(host.ctypes.util.find_library("CoreServices"))
            cf.CFURLCreateFromFileSystemRepresentation.restype = host.ctypes.c_void_p
            cf.CFURLCreateFromFileSystemRepresentation.argtypes = [host.ctypes.c_void_p, host.ctypes.c_char_p,
                                                                   host.ctypes.c_long, host.ctypes.c_bool]
            cf.CFRelease.argtypes = [host.ctypes.c_void_p]
            cs.CSBackupSetItemExcluded.restype = host.ctypes.c_int32
            cs.CSBackupSetItemExcluded.argtypes = [host.ctypes.c_void_p, host.ctypes.c_bool, host.ctypes.c_bool]
            _API = (cf, cs)
        except (OSError, AttributeError, TypeError):
            _API = False
    return _API or None

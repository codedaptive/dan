"""macOS sticky backup exclusions. Unavailable services leave every path for tmutil."""
import ctypes
import ctypes.util
import os

_API = None


def _api():
    """CoreFoundation and CoreServices through ctypes, loaded once; None where they cannot be loaded."""
    global _API
    if _API is None:
        try:
            cf = ctypes.CDLL(ctypes.util.find_library("CoreFoundation"))
            cs = ctypes.CDLL(ctypes.util.find_library("CoreServices"))
            cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
            cf.CFURLCreateFromFileSystemRepresentation.argtypes = [ctypes.c_void_p, ctypes.c_char_p,
                                                                   ctypes.c_long, ctypes.c_bool]
            cf.CFRelease.argtypes = [ctypes.c_void_p]
            cs.CSBackupSetItemExcluded.restype = ctypes.c_int32
            cs.CSBackupSetItemExcluded.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_bool]
            _API = (cf, cs)
        except (OSError, AttributeError, TypeError):
            _API = False
    return _API or None


def mark(paths: list[str]) -> list[str]:
    """Give each folder a sticky Time Machine exclusion; returns the ones that could not be marked through the API."""
    api = _api()
    if api is None:
        return paths
    cf, cs = api
    left = []
    for p in paths:
        b = os.fsencode(p)
        url = cf.CFURLCreateFromFileSystemRepresentation(None, b, len(b), True)
        if not url:
            left.append(p)
            continue
        try:
            if cs.CSBackupSetItemExcluded(url, True, False) != 0:
                left.append(p)
        finally:
            cf.CFRelease(url)
    return left

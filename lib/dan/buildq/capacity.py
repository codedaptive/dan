"""disk_free_gib: the free space of the volume holding a path, in GiB, as macOS judges it.

It returns the volume's available capacity for important usage (NSURLVolumeAvailableCapacityForImportantUsageKey),
bytes / 1024**3, or None when the value cannot be read. That key counts purgeable space (local snapshots, caches the
system will evict), which is space a build can have. statvfs, df and du leave purgeable space out, so they can report a
volume as full when it is not; they never judge free space here, not even as a fallback (Bob's ruling, 2026-11-23).

Python has no binding for the key, so osascript reads it through Foundation in a fixed JXA script. The path reaches
the script only as an argument (argv[0] of its run function), never written into the script's text, so no path can
change what the script does.
"""
from __future__ import annotations
from os import PathLike

# The SSH driver runs this file as standalone source with a stdlib command runner.
if __name__ == "__main__":
    _COMMAND_ERRORS = (OSError, ValueError)
else:
    from dan.model.errors import ProcessError
    _COMMAND_ERRORS = (ProcessError, OSError, ValueError)


# Annotations stay unevaluated, so the module imports on Apple's /usr/bin/python3 (3.9), which a bare ssh PATH finds.


_KEY = "NSURLVolumeAvailableCapacityForImportantUsageKey"

_SCRIPT = (
    "ObjC.import('Foundation');"
    " function run(argv) {"
    " var url = $.NSURL.fileURLWithPath(argv[0]);"
    f" var values = url.resourceValuesForKeysError($.NSArray.arrayWithObject('{_KEY}'), null);"
    f" return ObjC.unwrap(values.objectForKey('{_KEY}'));"
    " }"
)


def disk_free_gib(path: str | PathLike[str], *, proc) -> float | None:
    """The available capacity for important usage of the volume holding `path`, in GiB; None when osascript fails
    or prints no whole number of bytes."""
    try:
        argv = ["osascript", "-l", "JavaScript", "-e", _SCRIPT, str(path)]
        done = proc.run(argv)
    # ValueError: a NUL byte in the path, or output that is not UTF-8 (UnicodeDecodeError).
    except _COMMAND_ERRORS:
        return None
    if done.returncode != 0:
        return None
    try:
        return int(done.stdout.strip()) / 1024**3
    except ValueError:
        return None

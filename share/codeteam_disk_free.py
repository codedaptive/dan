"""disk_free_gib: the free space of the volume holding a path, in GiB, as macOS judges it.

It returns the volume's available capacity for important usage (NSURLVolumeAvailableCapacityForImportantUsageKey),
bytes / 1024**3, or None when the value cannot be read. That key counts purgeable space (local snapshots, caches the
system will evict), which is space a build can have. statvfs, df and du leave purgeable space out, so they can report a
volume as full when it is not; they never judge free space here, not even as a fallback (Bob's ruling, 2026-11-23).

Python has no binding for the key, so osascript reads it through Foundation in a fixed JXA script. The path reaches
the script only as an argument (argv[0] of its run function), never written into the script's text, so no path can
change what the script does.
"""
# Annotations stay unevaluated, so the module imports on Apple's /usr/bin/python3 (3.9), which a bare ssh PATH finds.
from __future__ import annotations

import subprocess
from os import PathLike

_KEY = "NSURLVolumeAvailableCapacityForImportantUsageKey"

_SCRIPT = (
    "ObjC.import('Foundation');"
    " function run(argv) {"
    " var url = $.NSURL.fileURLWithPath(argv[0]);"
    f" var values = url.resourceValuesForKeysError($.NSArray.arrayWithObject('{_KEY}'), null);"
    f" return ObjC.unwrap(values.objectForKey('{_KEY}'));"
    " }"
)


def disk_free_gib(path: str | PathLike[str]) -> float | None:
    """The available capacity for important usage of the volume holding `path`, in GiB; None when osascript fails,
    times out or prints no whole number of bytes."""
    try:
        # osascript answers in about a second; 10 s bounds a hung Foundation call without failing a busy machine.
        done = subprocess.run(
            ["osascript", "-l", "JavaScript", "-e", _SCRIPT, str(path)], capture_output=True, text=True, timeout=10
        )
    # ValueError: a NUL byte in the path, or output that is not UTF-8 (UnicodeDecodeError).
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    try:
        return int(done.stdout.strip()) / 1024**3
    except ValueError:
        return None

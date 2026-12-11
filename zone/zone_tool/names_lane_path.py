"""Whether a target names a manifest lane's path (names_lane_path)."""
import os


def names_lane_path(path: str, target: str) -> bool:
    """Whether target names the manifest `path`, slashes at either end aside."""
    return os.path.normpath(target.strip("/")) == os.path.normpath(path.strip("/"))

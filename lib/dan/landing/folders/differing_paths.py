from hashlib import sha1

from dan.landing.shared.cache import _GENERATED_CACHE_DIRS
from dan.model.git import Entry

LOCAL_DATA = frozenset((".jin", ".ccting", *_GENERATED_CACHE_DIRS))


def differing_paths(files: dict[str, bytes], tip: dict[str, Entry]) -> list[str]:
    """The sorted paths whose content is not tip's blob at that path, local tool data and the top-level .git aside."""
    return sorted(path for path, content in files.items()
                  if path != ".git" and LOCAL_DATA.isdisjoint(path.split("/"))
                  and (path not in tip or tip[path].oid != sha1(b"blob %d\0" % len(content) + content).hexdigest()))

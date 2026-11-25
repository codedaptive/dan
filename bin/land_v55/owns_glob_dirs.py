from __future__ import annotations


def owns_glob_dirs(owns: list[str]) -> list[str]:
    """The literal directory of each owns entry that holds a wildcard (* ? [): its leading path components before the
    first one with a wildcard, duplicates dropped, in order (`tests/x/integration/test_*` gives `tests/x/integration`).
    An entry without a wildcard gives nothing, nor does one whose first component has one. zit widens its folder with
    these for the run, since a glob's matches are listed from the main checkout and miss files a joined request added
    on the zone's tip; the directory holds them."""
    dirs = []
    for entry in owns:
        parts = entry.split("/")
        literal = next((i for i, part in enumerate(parts) if any(ch in part for ch in "*?[")), None)
        if literal:
            dirs.append("/".join(parts[:literal]))
    return list(dict.fromkeys(dirs))

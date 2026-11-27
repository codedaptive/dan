# clean_dirs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def clean_dirs() -> tuple[str, ...]:
    """The folders `make zone-clean` removes: the words of zone/zone.mk's `CLEAN_DIRS ?=` line, read at each call so
    zone.mk stays their one source."""
    for line in (HERE.parent / "zone" / "zone.mk").read_text().splitlines():
        name, sep, words = line.partition("?=")
        if sep and name.strip() == "CLEAN_DIRS":
            return tuple(words.split())
    return ()

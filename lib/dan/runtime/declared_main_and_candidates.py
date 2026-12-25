from __future__ import annotations

from collections.abc import Mapping

from dan.manifest.branch_lines import branch_lines


def declared_main_and_candidates(m: Mapping) -> set[str]:
    """The flat [branches] main and every candidate the manifest's [branches] declares."""
    names = {line.candidate for line in branch_lines(m) if line.candidate}
    main = m.get("branches", {}).get("main")
    if main:
        names.add(main)
    return names

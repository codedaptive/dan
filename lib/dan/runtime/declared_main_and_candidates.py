from __future__ import annotations

from collections.abc import Mapping

from dan.manifest.branch_lines import branch_lines
from dan.manifest.landing import uses_v55


def declared_main_and_candidates(m: Mapping) -> set[str]:
    names = {line.candidate for line in branch_lines(m) if line.candidate}
    main = m.get("branches", {}).get("main") or ("main" if uses_v55(m) else "")
    if main:
        names.add(main)
    return names

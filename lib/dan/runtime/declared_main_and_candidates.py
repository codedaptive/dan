from __future__ import annotations

from collections.abc import Mapping

from dan.manifest.branch_lines import branch_lines


def declared_main_and_candidates(m: Mapping) -> set[str]:
    names = {line.candidate for line in branch_lines(m) if line.candidate}
    names.add(m.get("branches", {}).get("main") or "main")
    return names

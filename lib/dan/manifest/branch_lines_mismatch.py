from __future__ import annotations

from collections.abc import Mapping

from dan.manifest.branch_lines import branch_lines

_ABSENT = object()


def _differs(key: str, value: object, field: str, expected: str | None) -> str | None:
    if value is _ABSENT or value == expected:
        return None
    wanted = "is absent" if expected is None else f"= {expected!r}"
    return f"{key} = {value!r} but branches.lines[0].{field} {wanted}"


def branch_lines_mismatch(m: Mapping) -> str | None:
    first = branch_lines(m)[0]
    branches = m.get("branches", {})
    if "lines" not in branches:
        return None
    if "base" not in m:
        return f"base is absent but branches.lines[0].develop = {first.develop!r}"
    return (_differs("base", m["base"], "develop", first.develop)
            or _differs("branches.develop", branches.get("develop", _ABSENT), "develop", first.develop)
            or _differs("branches.candidate", branches.get("candidate", _ABSENT), "candidate", first.candidate))

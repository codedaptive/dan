from __future__ import annotations

_OWNERS = {
    "ccjin": "Jin",
    "ccting": "Ting",
    "cctao": "Tao",
    "ccwuji": "Wuji",
    "ccxiu": "Xiu",
    "ccdan": "Dan",
    "zone-tool": "zonetool",
    "ccdan slot": "buildq",
    "ccdan mail-forward": "Dan",
}


def tool_owner(tool: str) -> str | None:
    return _OWNERS.get(tool)

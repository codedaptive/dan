_OWNERS = {
    "ccjin": "Jin",
    "ccting": "Ting",
    "cctao": "Tao",
    "ccwuji": "Wuji",
    "ccxiu": "Xiu",
    "ccdan": "Dan",
}


def tool_owner(tool: str) -> str | None:
    return _OWNERS.get(tool)

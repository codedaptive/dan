def jin_rerun(rc: int, repeated: bool) -> str:
    if rc == 4:
        return "broken"
    return "settle" if repeated else "repeat"

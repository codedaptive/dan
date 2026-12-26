from dan.buildq.slot.jin_repeats import jin_repeats


def jin_rerun(rc: int, repeated: bool) -> str:
    if rc == 4:
        return "broken"
    return "repeat" if jin_repeats(rc, repeated) else "settle"

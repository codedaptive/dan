RAN_NOTHING_DETAIL = "ran nothing: the suite recorded no test"


def ran_nothing(row: dict) -> bool:
    return row.get("result") == "could not run" and row.get("detail") == RAN_NOTHING_DETAIL

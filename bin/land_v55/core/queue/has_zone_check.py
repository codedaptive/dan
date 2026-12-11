# has_zone_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def has_zone_check(check_cmd: str, make_check: bool) -> bool:
    return bool(check_cmd) or make_check

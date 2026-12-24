from dan.fakes.wuji_holds import wuji_holds
from dan.model.errors import WujiRefused


def wuji_can_promote(parents: dict, branch: str, tip: str, commit: str) -> bool:
    if wuji_holds(parents, tip, commit):
        return False
    if wuji_holds(parents, commit, tip):
        return True
    raise WujiRefused({
        "verb": "promote", "ok": False, "exit": 3, "outcome": "not-forward",
        "lines": [
            f"{branch} is at {tip}, which {commit} does not hold: a protected branch moves only forward",
            "nothing moved or pushed",
        ],
        "found": tip, "to": commit,
    })

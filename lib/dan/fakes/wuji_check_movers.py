from dan.fakes.wuji_holds import wuji_holds
from dan.model.errors import WujiRefused


def wuji_check_movers(movers: tuple[str, ...], squashes: dict, parents: dict, origin: str) -> None:
    for zone in movers:
        if zone not in squashes:
            continue
        squash = squashes[zone]["commit"]
        if wuji_holds(parents, origin, squash):
            raise WujiRefused({
                "verb": "after-publish", "ok": False, "exit": 3, "outcome": "refused",
                "lines": [f"zone {zone}'s squash {squash} is on origin: --move replays only after a hotfix"],
            })

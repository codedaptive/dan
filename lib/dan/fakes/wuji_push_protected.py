from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.fakes.wuji import FakeWuji


def wuji_push_protected(wuji: "FakeWuji", branch: str, tip: str) -> None:
    wuji.protected[branch] = tip
    ref = "refs/heads/" + branch
    wuji._ref(ref, tip)
    if wuji.git:
        wuji.git.push_ref(wuji.config[0], wuji.config[4], ref, tip)

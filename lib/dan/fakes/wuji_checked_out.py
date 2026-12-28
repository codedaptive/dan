from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.fakes.wuji import FakeWuji


def wuji_checked_out(wuji: "FakeWuji", repo, ref):
    if wuji.git:
        return [w.path for w in wuji.git.worktrees(repo) if w.branch == ref]
    return [str(repo)] if wuji.checked_out else []

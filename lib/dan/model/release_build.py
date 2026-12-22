from typing import Literal, NamedTuple


class ReleaseBuild(NamedTuple):
    state: Literal["passed", "failed", "pending", "none"]
    run: str

    @classmethod
    def from_runs(cls, rows: list[dict]) -> "ReleaseBuild":
        if not rows:
            return cls("none", "")
        newest = rows[0]
        if newest["status"] != "completed":
            return cls("pending", newest["url"])
        return cls("passed" if newest["conclusion"] == "success" else "failed", newest["url"])

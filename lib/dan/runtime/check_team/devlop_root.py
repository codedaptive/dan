from pathlib import Path

from dan.ports.files import Files
from dan.runtime.team import TEAM_LINKS


def devlop_root(files: Files, home: Path) -> list[tuple[bool, str, str]]:
    root = home / "devlop"
    rows = []
    for path, lane in (
        (root / TEAM_LINKS, "runtime"),
        (root / ".codeteam-hosts.json", "runtime"),
        (root / ".codeteam-mail-outbox", "shared"),
        (root / "ddfactory", "hooks"),
        (root / "sandbox", "loop"),
    ):
        if files.exists(path) or files.is_link(path):
            rows.append((False, f"Dan entry at the top of ~/devlop: {path} ({lane})",
                         f"lane {lane} moves it off ~/devlop's root; check-team moves nothing"))
    return rows or [(True, "no Dan entries at the top of ~/devlop", "")]

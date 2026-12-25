from pathlib import Path

from dan.cli.check_director import check_director
from dan.cli.write_report_file import write_report_file


def director_report(team, a, env, text) -> Path:
    check_director(team, a, env, text)
    root = team.data.root
    write_report_file(root, a.sender, a.to, text.encode())
    return root / "design" / a.sender / "ledger" / "reports" / a.to

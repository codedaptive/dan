from collections.abc import Mapping
from pathlib import Path

from dan.patrol.layout_drift import layout_drift
from dan.ports.files import Files
from dan.ports.git import GitIndex
from dan.team.own_work_tree import own_work_tree


def layout_drift_report(files: Files, git: GitIndex, repo: Path, base: str,
                        worktrees: Mapping[str, Path], report: Path) -> list[str]:
    layout = repo / "layout.toml"
    if files.exists(layout):
        lines = layout_drift(files.read_text(layout), base, git.tree(str(repo), base).keys(),
                             {lane: git.files(str(wt), untracked=True)
                              for lane, wt in worktrees.items() if own_work_tree(git, files, wt)})
    else:
        lines = layout_drift(None, base, (), {})
    files.ensure_folder(report.parent)
    body = "".join(f"- {line}\n" for line in lines) or "No drift.\n"
    files.write_atomic(report, "# Layout drift\n\n" + body)
    return lines

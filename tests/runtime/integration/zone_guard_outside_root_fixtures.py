from types import SimpleNamespace


def outside_root_command(guard: SimpleNamespace, command: str) -> str:
    root = guard.outside / ".claude/worktrees/agent-a1"
    newline = guard.outside / "n\nl/.claude/worktrees/agent-a1"
    no_git = guard.outside / "no-git/.claude/worktrees/agent-a1"
    for tree in (root, newline):
        (tree / ".git").mkdir(parents=True)
    (root / "packages").mkdir()
    no_git.mkdir(parents=True)
    return command.replace("{outside_root}", str(root)).replace("{newline_root}", str(newline)).replace(
        "{no_git_root}", str(no_git))

"""WorktreeRemove (global): remove a worktree made by worktree-create.py only when it
holds nothing (no uncommitted files, no commits beyond its starting commit). Anything
else stays: for team worktrees, codeteam's sweep removes it once its work is accepted."""
from pathlib import Path
from dan.model.errors import GitError
from dan.paths.is_agent_tree import is_agent_tree


def remove(ctx, data):
    for value in data.values():
        if not isinstance(value, str) or not value.startswith("/") or not ctx.isdir(value):
            continue
        path = Path(value)
        try:
            if ctx.ports.git.root(value) != ctx.ports.files.realpath(path):
                continue
            common = ctx.ports.git.git_dir(value, common=True)
            mark = Path(common) / "worktree-hook" / path.name
            start = ctx.ports.files.read_text(mark).strip() if ctx.ports.files.exists(mark) else ""
            if not start or ctx.ports.git.status(value, untracked="normal") or ctx.ports.git.resolve(value) != start:
                return
            branch = ctx.branch(value)
        except GitError:
            continue
        if is_agent_tree(value, branch):
            return
        try:
            ctx.ports.git.remove_worktree(common, value)
        except GitError:
            pass
        if branch == f"worktree-{path.name}":
            try:
                ctx.ports.git.delete_branch(common, branch)
            except GitError:
                pass
        ctx.ports.files.remove(mark, missing_ok=True)
        break

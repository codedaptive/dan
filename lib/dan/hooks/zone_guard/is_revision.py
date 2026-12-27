from dan.hooks.session import Session
from dan.model.errors import GitError


def is_revision(ctx: Session, folder: str, word: str) -> bool:
    try:
        ctx.ports.guarded.resolve(folder, word)
    except GitError:
        return False
    return True

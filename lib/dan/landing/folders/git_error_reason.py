from dan.model.errors import GitError


def git_error_reason(error: GitError) -> str:
    """Git's own words on one line, without its destination and hint lines."""
    lines = error.stderr.decode(errors="replace").splitlines()
    kept = " ".join(line for line in lines if not line.startswith(("To ", "hint:")))
    return " ".join((kept.strip() or str(error)).split())

from dan.model.errors import JinError


class JinIndexUnavailable(JinError):
    """Ting could not sync the worktree index, so Jin was not started."""

from dan.model.errors import JinError


class JinQueueUnavailable(JinError):
    """Jin could not reach the build queue."""

from .version import Version


def allowed_next(last: Version | None, unpublished: Version | None) -> tuple[Version, ...]:
    base = max((v for v in (last, unpublished) if v is not None), default=None)
    if base is None:
        return Version(0, 1, 0), Version(1, 0, 0)
    major, minor, patch = base
    choices = (Version(major, minor, patch + 1), Version(major, minor + 1, 0))
    return choices + (Version(1, 0, 0),) if major == 0 else choices

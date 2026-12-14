"""Expand a supplied home, consulting the account directory only for named users."""


def expand_home(path, home, named_user):
    if path == "~" or path.startswith("~/"):
        return home.rstrip("/") + path[1:] or "/"
    if path.startswith("~"):
        user, slash, tail = path[1:].partition("/")
        if "\0" in user:
            raise ValueError("embedded null byte")
        root = named_user(user)
        if root:
            return root.rstrip("/") + slash + tail or "/"
    return path

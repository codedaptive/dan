"""The tracked file a dotted import names, and how many of its parts were the module."""

# Packages that sit on sys.path under another folder: their first part is the folder below.
PACKAGE_ROOTS = {"codeteam2": "v2/codeteam2", "land_v55": "bin/land_v55"}


def module_file(parts: list[str], tracked: set[str], start: str | None = None) -> tuple[str, int] | None:
    """(file, used) for the module parts[:used] (the rest are attributes), or None when it is no repo module.

    Absolute (start None): codeteam2.* and land_v55.* walk their package folders; any other first part is
    share/<it>.py. Relative: start is the package folder the dots lead to and every part walks from there. A
    package is its __init__.py; a module is <part>.py."""
    used = 0
    if start is None:
        if parts[0] not in PACKAGE_ROOTS:
            share = f"share/{parts[0]}.py"
            return (share, 1) if share in tracked else None
        start, used = PACKAGE_ROOTS[parts[0]], 1
    base = start
    found = (f"{base}/__init__.py", used) if f"{base}/__init__.py" in tracked else None
    for part in parts[used:]:
        candidate = f"{base}/{part}"
        if f"{candidate}.py" in tracked:
            return f"{candidate}.py", used + 1
        if f"{candidate}/__init__.py" not in tracked:
            break
        base, used = candidate, used + 1
        found = (f"{base}/__init__.py", used)
    return found

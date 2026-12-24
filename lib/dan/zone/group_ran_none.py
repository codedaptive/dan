"""Whether a Swift package's integration or validation run ran no test at all (group_ran_none)."""
from pathlib import Path

from dan.failures.strip_colour import lane_strip_colour
from dan.zone.read_scope_root import read_scope_root
from dan.zone.storage import is_file
from dan.zone.swift_targets import GROUP_FOLDERS, in_folder, swift_targets


def tests_ran(lines: list[str], *, ports) -> bool:
    """Count a positive summary from either XCTest or Swift Testing, even if the other ran zero."""
    return any(ports.rules.lane_shows_ran(line) for line in map(lane_strip_colour, lines))


def group_ran_none(root: Path, scope: str | None, group: str, lines: list[str], *, ports) -> str | None:
    """The reason a run that exited 0 is a FAIL, or None: the run proves the integration or validation group, its
    --scope DIR's nearest root (read_scope_root) has a Package.swift declaring a .testTarget whose path: is under
    that group's folder, and no line of the run's whole log, colour stripped, shows a test ran (the shared rule,
    lane_shows_ran).
    When read_scope_root finds no root below the worktree root for a DIR at or under it, the worktree's own
    Package.swift counts: read_scope_root gives None for the root itself, which scope_dirs reads as the whole tree.
    A nearest root holding no Package.swift (a Cargo.toml or pyproject.toml root) gives None, never a parent's gate.
    A green run that ran no test while the package declares a test target of its group proves nothing about that
    group, so it must not record PASS or NO TESTS.

    The manifest is read as text, with no Swift toolchain: that is the known limit. A path: computed in Swift (a
    variable, a string built at run time) is not seen, and neither is SwiftPM's default Tests/<name> for a target
    with no path:; either such target is read as having no path, so it never counts as the group's."""
    folder = GROUP_FOLDERS.get(group)
    if folder is None or not scope:
        return None
    rroot, target = ports.files.resolve(root), ports.files.resolve(root / scope)
    package = read_scope_root(root, scope, ports=ports) or (
        rroot if target == rroot or rroot in target.parents else None)
    if package is None or not is_file(package / "Package.swift", ports=ports):
        return None
    manifest = package / "Package.swift"
    targets = swift_targets(ports.files.read_text(manifest, errors="replace"))
    if not any(in_folder(path, folder) for _, path in targets):
        return None
    if tests_ran(lines, ports=ports):
        return None
    return (f"{manifest.relative_to(rroot)} declares {group} test targets under {folder}/ "
            f"but the run executed no test")

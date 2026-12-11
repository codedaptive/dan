"""Each lane's interface: what other lanes, tools and machines rely on, read from the tracked files."""
from pathlib import Path

from interface.command_items import command_items
from interface.env_items import env_items
from interface.exported_loads import exported_loads
from interface.fixed_paths import fixed_paths
from interface.import_items import import_items
from interface.is_shell import is_shell
from interface.is_test_file import is_test_file
from interface.owner_of import owner_of
from interface.module_name import module_name
from interface.path_load_items import path_load_items
from interface.provides import provides
from interface.python_tree import python_tree
from interface.record_items import record_items
from interface.sections import SECTIONS


def _text(path: Path) -> str | None:
    """The file's text, or None for a binary (a NUL byte) or missing file."""
    if not path.is_file():
        return None
    data = path.read_bytes()
    return None if b"\0" in data else data.decode("utf-8", errors="replace")


def extract(repo: Path, manifest: dict, files: list[str], teams_root: Path,
            launchd_dir: Path) -> dict[str, dict[str, list[str]]]:
    """{lane: {section: sorted unique items}} for every manifest lane, the five SECTIONS always, in order.

    A lane's own commands, records and environment variables come from its files that are not tests (a test's
    literals are no promise to anyone); what it is imported by comes from every other lane's Python, tests
    included, since a test that imports a name breaks when it goes."""
    lanes = manifest["lanes"]
    result = {lane["name"]: {section: set() for section in SECTIONS} for lane in lanes}
    tracked = set(files)
    texts = {rel: text for rel in sorted(tracked) if (text := _text(Path(repo) / rel)) is not None}
    trees = {rel: tree for rel, text in texts.items() if (tree := python_tree(rel, text)) is not None}
    exported = exported_loads(trees, tracked)
    for rel, text in texts.items():
        lane = owner_of(rel, lanes)
        tree = trees.get(rel)
        shell = text if tree is None and is_shell(rel, text) else None
        if lane is not None and not is_test_file(rel):
            result[lane]["Commands"] |= command_items(rel, tree)
            result[lane]["Records and state files"] |= record_items(tree, shell)
            result[lane]["Environment variables"] |= env_items(tree, shell)
        if tree is None:
            continue
        for target, item in import_items(rel, tree, tracked) | path_load_items(tree, exported.get(rel, {})):
            name = item[len(module_name(target)) + 1:] if item.startswith(module_name(target) + ".") else None
            if name and target in trees and not provides(trees[target], name):
                continue  # the importer still lists it, but the module no longer gives it
            owner = owner_of(target, lanes)
            if owner is not None and owner != lane:
                result[owner]["Imported by other lanes"].add(item)
    for path in fixed_paths(Path(repo), tracked, teams_root, launchd_dir):
        owner = owner_of(path, lanes)
        if owner is not None:
            result[owner]["Fixed paths"].add(path)
    return {lane: {section: sorted(items) for section, items in sections.items()} for lane, sections in result.items()}

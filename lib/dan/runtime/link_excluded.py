from collections.abc import Iterable, Mapping
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.files import record_text
from dan.ports.session import WorktreePorts


def _exclude(ports: WorktreePorts, tree: Path, rel: str, mark: str, names: Iterable[str]) -> bool:
    files = ports.files
    common = ports.proc.run(
        ["git", "-C", str(tree), "rev-parse", "--path-format=absolute", "--git-common-dir"], stdin=None
    )
    git_dir = record_text(common.stdout, "strict").strip()
    if not git_dir:
        return False
    exclude = Path(git_dir) / "info" / "exclude"
    files.ensure_folder(exclude.parent)
    text = files.read_text(exclude) if files.exists(exclude) else ""
    want = [f"/{rel}/{name}\n" for name in names if f"/{rel}/{name}\n" not in text.splitlines(keepends=True)]
    if want:
        if f"# {mark}" not in text.splitlines():
            text = text.rstrip("\n") + ("\n" if text.strip() else "") + f"# {mark}\n"
        files.write_text(exclude, text + "".join(want))
    return True


def _link_if_ignored(ports: WorktreePorts, tree: Path, path: str, source: Path) -> bool:
    files = ports.files
    link = Path(tree) / path
    if files.is_link(link):
        files.remove(link)
    files.symlink(link, source)
    ignored = False
    try:
        check = ports.proc.run(["git", "-C", str(tree), "check-ignore", "-q", path], capture="inherit", stdin=None)
        ignored = check.returncode == 0
    finally:
        if not ignored:
            files.remove(link)
    return ignored


def link_excluded(
    ports: WorktreePorts, tree: Path, rel: str, mark: str, names: Iterable[str], links: Mapping[str, Path]
) -> tuple[list[str], list[str]]:
    """Link each {name: source} into <tree>/<rel>, replacing a link already there, kept out of git by the repo's
    info/exclude, which lists `names` under `# <mark>`. A link git would still see is removed again. Returns
    (linked, refused) names. A file or git failure is not raised: the name it stopped at and those after it are
    refused, or every name when it came before the first link."""
    try:
        if not _exclude(ports, tree, rel, mark, names):
            return [], list(links)
    except (OSError, ProcessError):
        return [], list(links)
    linked, refused = [], []
    for index, (name, source) in enumerate(links.items()):
        try:
            ignored = _link_if_ignored(ports, tree, f"{rel}/{name}", source)
        except (OSError, ProcessError):
            return linked, refused + list(links)[index:]
        (linked if ignored else refused).append(name)
    return linked, refused

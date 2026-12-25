from collections.abc import Iterable, Mapping
from pathlib import Path

from dan.model.files import record_text
from dan.ports.session import WorktreePorts


def link_excluded(
    ports: WorktreePorts, tree: Path, rel: str, mark: str, names: Iterable[str], links: Mapping[str, Path]
) -> tuple[list[str], list[str]]:
    """Link each {name: source} into <tree>/<rel>, kept out of git by the repo's info/exclude, which lists `names`
    under `# <mark>`. A link git would still see is removed again. Returns (linked, refused) names."""
    files = ports.files
    linked, refused = [], []
    common = ports.proc.run(
        ["git", "-C", str(tree), "rev-parse", "--path-format=absolute", "--git-common-dir"], stdin=None
    )
    git_dir = record_text(common.stdout, "strict").strip()
    if not git_dir:
        return linked, refused
    exclude = Path(git_dir) / "info" / "exclude"
    files.ensure_folder(exclude.parent)
    text = files.read_text(exclude) if files.exists(exclude) else ""
    want = [f"/{rel}/{name}\n" for name in names if f"/{rel}/{name}\n" not in text.splitlines(keepends=True)]
    if want:
        if f"# {mark}" not in text.splitlines():
            text = text.rstrip("\n") + ("\n" if text.strip() else "") + f"# {mark}\n"
        files.write_text(exclude, text + "".join(want))
    for name, source in links.items():
        link = Path(tree) / rel / name
        files.symlink(link, source)
        check = ports.proc.run(
            ["git", "-C", str(tree), "check-ignore", "-q", f"{rel}/{name}"], capture="inherit", stdin=None
        )
        if check.returncode == 0:
            linked.append(name)
        else:
            files.remove(link)
            refused.append(name)
    return linked, refused

"""Whether an index still holds only the files its snapshot recorded."""
from dan.zone.check_index_files import DISPOSABLE, check_index_files
from dan.zone.check_ting_schema import check_ting_schema


def check_unchanged(root, index, snapshot, ports) -> str | None:
    """Why the snapshot's files must stay, or None when those still present are the same and ccting.db is Ting's."""
    foreign = check_ting_schema(root, index, ports)
    present = check_index_files(index, ports)
    if index / "ccting.db" not in present:
        return f"{index / 'ccting.db'} was removed or replaced; nothing removed"
    added = [name for name in ports.files.list_folder(index) if name in DISPOSABLE and index / name not in snapshot]
    if added:
        return f"{index} has a new file since the check ({', '.join(added)}); nothing removed"
    changed = [path.name for path, identity in present.items() if identity != snapshot.get(path)]
    if changed:
        return f"{index} files changed since the check ({', '.join(changed)}); nothing removed"
    return foreign and f"{index / 'ccting.db'} was replaced: {foreign}"

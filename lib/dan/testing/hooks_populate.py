from pathlib import Path


def populate(files, folders, contents, links):
    for folder in folders:
        files.ensure_folder(folder)
    for name, data in contents.items():
        files.ensure_folder(Path(name).parent)
        files.write(name, data)
    files.links.update({Path(name): target for name, target in links.items()})

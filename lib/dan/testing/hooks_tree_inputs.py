from pathlib import Path

from dan.testing.hooks_config_items import config_items
from dan.testing.hooks_hook_inputs import hook_inputs


def tree_inputs(folder, env=None, raw="", **options):
    import os
    import stat

    inputs = hook_inputs(env, raw, **options)
    files, git = inputs["ports"].files, inputs["ports"].git
    inodes = {}
    for top, dirs, names in os.walk(folder):
        base = Path(top)
        files.ensure_folder(base)
        if ".git" in dirs:
            git.init(str(base))
            files.ensure_folder(base / ".git")

            if (base / ".git/config").is_file():
                for key, value in config_items(base / ".git/config"):
                    git.set_config(str(base), key, value)
        for name in dirs + names:
            path = base / name
            if path.is_symlink():
                files.links[path] = str(path.readlink())
                if name in dirs:
                    dirs.remove(name)
            elif name in names and stat.S_ISREG(path.stat().st_mode):
                try:
                    info = path.stat()
                    identity = info.st_dev, info.st_ino
                    if identity in inodes:
                        files.hardlink(inodes[identity], path)
                    else:
                        files.write(path, path.read_bytes())
                        inodes[identity] = path
                except PermissionError:
                    continue
                if ".git" not in path.parts:
                    for repo in git.repositories:
                        if path.is_relative_to(repo):
                            rel = str(path.relative_to(repo))
                            work = git.working(repo)
                            work.files[rel] = work.index[rel] = files.read_bytes(path)
                if name in (".gitconfig", "config"):
                    git.config_files[str(path)] = config_items(path)
    return inputs

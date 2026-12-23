"""Fresh in-memory hook dependencies. Each case owns its namespace and process table."""
from io import StringIO
from pathlib import Path
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.proc import FakeProc
from dan.fakes.team_memory import FakeTeamMemory


class MemoryPick:
    def __init__(self):
        self.memory = FakeTeamMemory()
        self.calls = []
        self.error = None

    def __call__(self, manifest, manifest_path, team_home, team, user_home):
        self.calls.append((manifest, manifest_path, team_home, team, user_home))
        if self.error:
            raise self.error
        return self.memory


def hook_inputs(env=None, raw="", *, cwd="/", root="/dan", files=None):
    clock = files.clock if files else FakeClock()
    files = files or FakeFiles(clock=clock)
    git = FakeGit(clock)
    env = {"HOME": "/home", **(env or {})}
    ports = SimpleNamespace(clock=clock, files=files, proc=FakeProc(clock, cwd=cwd, env=env), git=git, guarded=git,
                            team_memory=MemoryPick())
    return dict(ports=ports, env=env, cwd=cwd, root=Path(root), python="python3", parent_pid=123,
                stdin=StringIO(raw), stdout=StringIO(), stderr=StringIO())


def populate(files, folders, contents, links):
    for folder in folders:
        files.ensure_folder(folder)
    for name, data in contents.items():
        files.ensure_folder(Path(name).parent)
        files.write(name, data)
    files.links.update({Path(name): target for name, target in links.items()})


def tree_inputs(folder, env=None, raw="", **options):
    """Import a pytest scratch tree into a private fake. Never follow a fixture symlink."""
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


def config_items(path):
    """Small fixture files containing [alias] or [remote "name"] tables."""
    from configparser import RawConfigParser
    parser = RawConfigParser(strict=False)
    parser.read(path)
    return [(section.replace(' "', '.').rstrip('"') + "." + key, value)
            for section in parser.sections() for key, value in parser.items(section)]


def decision_rows(pattern="*.json"):
    """The same recorded inputs and expected streams for fake and real hook runs."""
    import json

    tables = Path(__file__).resolve().parents[3] / "zone/tests/hook_cases"
    for table in sorted(tables.glob(pattern)):
        for i, group in enumerate(json.loads(table.read_text())):
            for j, row in enumerate(group["cases"]):
                yield f"{table.stem}-{i}-{j}", group["setup"], row

"""One linked request, its zone branch and a working tree shared by hook events."""
import json
from pathlib import Path

from dan.paths.env_name import env_name
from dan.paths.team import TEAM
from dan.testing.hooks import hook_inputs


class Request:
    def __init__(self):
        self.home = Path("/home")
        self.team = self.home / "devlop/team-x"
        self.repo = str(self.team / "repo")
        self.root = self.team / "wo/zone/request-one"
        self.work = str(self.root)
        self.manifest = self.team / "team.toml"
        self.env = {
            "HOME": str(self.home),
            env_name("CODETEAM_HOME"): "/home/devlop/codeteam",
            env_name("CODETEAM_SWT"): str(self.team / "workcrews/zone/swt"),
            env_name("CODETEAM_SESSION"): "zone",
            env_name("CODETEAM_ZONE"): "zone",
            env_name("CODETEAM_OWNS"): "zone",
            env_name("CODETEAM_MANIFEST"): str(self.manifest),
        }
        self.ports = hook_inputs(self.env)["ports"]
        self.files = self.ports.files
        self.git = self.ports.git
        self.git.init(self.repo)
        self.git.working(self.repo).branch = "refs/heads/zone/zone"
        self.git.working(self.repo).files.update({
            "zone/schema.json": b"base\n", "other/Generated.swift": b"base\n", "other/tracked.txt": b"base\n"})
        self.base = self.commit(self.repo, "base")
        self.git.add_worktree(self.repo, self.work, "zone/zone", branch="request/request-one")
        self.record = self.link(self.root, "request")
        self.zone_folder = self.team / "zwt/zone"
        self.git.add_worktree(self.repo, str(self.zone_folder), self.base, detached=True)
        self.link(self.zone_folder, "zone")
        self.put(self.manifest, f'product = "{TEAM}"\n[land]\njin = 2\nhistory = "ccwuji"\n'
                 'root_files = ["jin.toml", "validation"]\n'
                 'generated = { "other/Generated.swift" = ["zone/*.json"] }\n'
                 '[[lanes]]\nname = "zone"\npath = "zone"\n')

    def link(self, folder, kind):
        gd = Path(self.git.git_dir(str(folder)))
        self.put(folder / ".git", f"gitdir: {gd}\n")
        for rel, data in self.git.working(str(folder)).files.items():
            self.put(folder / rel, data)
        record = gd / "wuji-folder.json"
        self.put(record, json.dumps(dict(kind=kind, zone="zone", base=self.base, request=folder.name,
                                         work_order_paths=[], needed_paths=[], parent="zone/zone")))
        return record

    def put(self, path, data):
        self.files.ensure_folder(path.parent)
        self.files.write(path, data)

    def change(self, rel, data, folder=None):
        folder = folder or self.root
        self.put(folder / rel, data)
        self.git.working(str(folder)).files[rel] = self.files.read_bytes(folder / rel)

    def commit(self, repo, message):
        self.git.stage(repo)
        return self.git.commit(repo, message)
